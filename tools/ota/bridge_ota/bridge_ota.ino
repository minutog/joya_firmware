#include <Arduino.h>
#include <NimBLEDevice.h>
#include <Preferences.h>

// Serial protocol consumed by tools/ota/joya_console.py. Joya's SMP RX does not
// reassemble ATT writes: every request must fit in one MTU-3 write.
static constexpr size_t MAX_SMP_PACKET = 512;
static constexpr size_t MAX_LINE = 2 * MAX_SMP_PACKET + 32;
static constexpr uint32_t AUTH_TIMEOUT_MS = 5000;
static constexpr uint32_t SCAN_TIMEOUT_MS = 4000;
static const char* const BASE = "a407e00a-00c1-464d-9173-2cb8be58";
static const char* const SMP_SERVICE = "8d53dc1d-1db7-4cd3-868b-8a527460aa84";
static const char* const SMP_CHAR = "da2e7828-fbce-4e01-ae9e-261174997c48";

static NimBLEClient* client = nullptr;
static NimBLERemoteCharacteristic *cmdTx = nullptr, *cmdRx = nullptr, *authRx = nullptr;
static NimBLERemoteCharacteristic *nameChr = nullptr, *diagChr = nullptr;
static NimBLERemoteCharacteristic *historyInfo = nullptr, *historyCtrl = nullptr, *historyData = nullptr;
static NimBLERemoteCharacteristic *batteryChr = nullptr, *measurementChr = nullptr, *smpChr = nullptr;
static bool legacy = false, authenticated = false, smpReady = false;
static bool cmdSubscribed = false, diagSubscribed = false, batterySubscribed = false, measurementSubscribed = false;
static bool historySubscribed = false;
static volatile uint8_t authReply = 0;
static volatile bool unexpectedDisconnect = false;
static bool intentionalDisconnect = false;
static String targetMac, inputLine;
static uint8_t appId[16];
static Preferences preferences;
static SemaphoreHandle_t serialMutex;

static String uuid(uint16_t suffix) {
    char tail[5];
    snprintf(tail, sizeof(tail), "%04x", suffix);
    return String(BASE) + tail;
}

static void line(const String& value) {
    if (xSemaphoreTake(serialMutex, pdMS_TO_TICKS(1000)) == pdTRUE) {
        Serial.println(value);
        xSemaphoreGive(serialMutex);
    }
}

static String hexBytes(const uint8_t* data, size_t length) {
    static const char digits[] = "0123456789ABCDEF";
    String result;
    result.reserve(length * 2);
    for (size_t i = 0; i < length; ++i) {
        result += digits[data[i] >> 4];
        result += digits[data[i] & 15];
    }
    return result;
}

static bool decodeHex(const String& value, uint8_t* out, size_t capacity, size_t& count) {
    if (value.length() == 0 || (value.length() & 1) || value.length() / 2 > capacity) return false;
    count = value.length() / 2;
    for (size_t i = 0; i < count; ++i) {
        char a = value[2 * i], b = value[2 * i + 1];
        auto nibble = [](char c) -> int {
            if (c >= '0' && c <= '9') return c - '0';
            if (c >= 'A' && c <= 'F') return c - 'A' + 10;
            if (c >= 'a' && c <= 'f') return c - 'a' + 10;
            return -1;
        };
        int hi = nibble(a), lo = nibble(b);
        if (hi < 0 || lo < 0) return false;
        out[i] = (hi << 4) | lo;
    }
    return true;
}

static void clearGatt() {
    cmdTx = cmdRx = authRx = nameChr = diagChr = batteryChr = measurementChr = smpChr = nullptr;
    historyInfo = historyCtrl = historyData = nullptr;
    historySubscribed = false;
    cmdSubscribed = diagSubscribed = batterySubscribed = measurementSubscribed = false;
    authenticated = smpReady = false;
    authReply = 0;
}

class BridgeCallbacks : public NimBLEClientCallbacks {
    void onDisconnect(NimBLEClient*, int) override {
        clearGatt();
        if (!intentionalDisconnect) unexpectedDisconnect = true;
    }
};
static BridgeCallbacks callbacks;

static void onJoya(NimBLERemoteCharacteristic*, uint8_t* data, size_t size, bool) {
    if (size == 1 && (data[0] == 0x05 || data[0] == 0x06)) authReply = data[0];
    line("JOYA_RX " + hexBytes(data, size));
}
static void onDiag(NimBLERemoteCharacteristic*, uint8_t* data, size_t size, bool) {
    line("DIAG_RX " + hexBytes(data, size));
}
static void onHistory(NimBLERemoteCharacteristic*, uint8_t* data, size_t size, bool) {
    line("HISTORY_RX " + hexBytes(data, size));
}
static void onBattery(NimBLERemoteCharacteristic*, uint8_t* data, size_t size, bool) {
    line("BATTERY_RX " + hexBytes(data, size));
}
static void onMeasurement(NimBLERemoteCharacteristic*, uint8_t* data, size_t size, bool) {
    line("BATTERY_MEASUREMENT_RX " + hexBytes(data, size));
}
static void onSmp(NimBLERemoteCharacteristic*, uint8_t* data, size_t size, bool) {
    // Each notification is one labelled hex fragment for Python's SmpAssembler.
    line("SMP_RX " + hexBytes(data, size));
}

static bool connected() { return client && client->isConnected(); }
static void disconnectBle() {
    intentionalDisconnect = true;
    if (connected()) client->disconnect();
    clearGatt();
    unexpectedDisconnect = false;
    intentionalDisconnect = false;
}
static NimBLERemoteCharacteristic* characteristic(uint16_t service, uint16_t value) {
    if (!connected()) return nullptr;
    NimBLERemoteService* svc = client->getService(uuid(service).c_str());
    return svc ? svc->getCharacteristic(uuid(value).c_str()) : nullptr;
}
static bool discoverJoya() {
    cmdTx = characteristic(0x5000, 0x5001);
    cmdRx = characteristic(0x5000, 0x5002);
    authRx = characteristic(0x5100, 0x5101);
    nameChr = characteristic(0x5200, 0x5201);
    diagChr = characteristic(0x5200, 0x5202);
    batteryChr = characteristic(0x5300, 0x5301);
    measurementChr = characteristic(0x5300, 0x5302);
    return cmdTx && cmdRx && authRx;
}
static bool findTarget(NimBLEAddress& address) {
    NimBLEScan* scan = NimBLEDevice::getScan();
    scan->setActiveScan(true);
    NimBLEScanResults results = scan->getResults(SCAN_TIMEOUT_MS, false);
    for (int i = 0; i < results.getCount(); ++i) {
        const NimBLEAdvertisedDevice* device = results.getDevice(i);
        if (!device) continue;
        String candidate = device->getAddress().toString().c_str();
        candidate.toUpperCase();
        String name = device->getName().c_str();
        if ((!targetMac.isEmpty() && candidate == targetMac) ||
            (targetMac.isEmpty() && name.startsWith("Joya"))) {
            address = device->getAddress();
            scan->clearResults();
            return true;
        }
    }
    scan->clearResults();
    return false;
}
static void connectBle() {
    if (connected()) { line("ERR ALREADY_CONNECTED"); return; }
    clearGatt();
    NimBLEAddress address;
    if (!findTarget(address)) { line("ERR TARGET_NOT_FOUND"); return; }
    if (!client) {
        client = NimBLEDevice::createClient();
        if (!client) { line("ERR CLIENT_ALLOC"); return; }
        client->setClientCallbacks(&callbacks, false);
        client->setConnectTimeout(8000);
    }
    if (!client->connect(address, true, false, true)) { line("ERR CONNECT_FAILED"); return; }
    if (!legacy && !discoverJoya()) {
        disconnectBle();
        line("ERR JOYA_GATT_NOT_FOUND");
        return;
    }
    line("CONNECTED " + String(client->getPeerAddress().toString().c_str()) + " MTU=" + String(client->getMTU()));
}
static bool ensureJoya() {
    if (!connected()) { line("ERR NOT_CONNECTED"); return false; }
    if (!cmdRx && !discoverJoya()) { line("ERR JOYA_GATT_NOT_FOUND"); return false; }
    return true;
}
static void authenticate() {
    if (!ensureJoya()) return;
    if (authenticated) { line("OK AUTH"); return; }
    if (!cmdSubscribed) {
        if (!cmdTx->subscribe(true, onJoya)) { line("ERR AUTH_SUBSCRIBE_FAILED"); return; }
        cmdSubscribed = true;
    }
    authReply = 0;
    if (!authRx->writeValue(appId, sizeof(appId), true)) { line("ERR AUTH_WRITE_FAILED"); return; }
    uint32_t start = millis();
    while (connected() && !authReply && millis() - start < AUTH_TIMEOUT_MS) delay(10);
    if (!connected()) { line("ERR NOT_CONNECTED"); return; }
    if (authReply == 0x05) { authenticated = true; line("OK AUTH"); }
    else if (authReply == 0x06) line("ERR AUTH_REJECTED");
    else line("ERR AUTH_TIMEOUT");
}
static void enableSmp() {
    if (!ensureJoya()) return;
    if (!authenticated && !legacy) { line("ERR NOT_AUTHENTICATED"); return; }
    if (smpReady) { line("OK SMP_ALREADY_READY"); return; }
    const uint8_t command = 0x70;
    if (!cmdRx->writeValue(&command, 1, true)) { line("ERR ENABLE_FAILED"); return; }
    line("OK ENABLE_SENT");
}
static void discoverSmp() {
    if (!connected()) { line("ERR NOT_CONNECTED"); return; }
    // Dynamic SMP service appears after 0x70. Refresh on the same connection.
    const bool wasAuthenticated = authenticated;
    const bool wasHistory = historySubscribed;
    client->getServices(true);
    // The refresh invalidates every cached remote characteristic pointer.
    clearGatt();
    authenticated = wasAuthenticated;
    if (!legacy) {
        if (!discoverJoya()) { line("ERR JOYA_GATT_NOT_FOUND"); return; }
        if (wasAuthenticated) {
            if (!cmdTx->subscribe(true, onJoya)) { line("ERR CMD_SUBSCRIBE_FAILED"); return; }
            cmdSubscribed = true;
        }
    }
    NimBLERemoteService* service = client->getService(SMP_SERVICE);
    smpChr = service ? service->getCharacteristic(SMP_CHAR) : nullptr;
    if (!smpChr) { line("ERR SMP_NOT_FOUND"); return; }
    if (!smpChr->subscribe(true, onSmp)) { smpChr = nullptr; line("ERR SMP_SUBSCRIBE_FAILED"); return; }
    smpReady = true;
    if (wasHistory) {
        historyInfo = characteristic(0x5400, 0x5401);
        historyCtrl = characteristic(0x5400, 0x5402);
        historyData = characteristic(0x5400, 0x5403);
        if (historyData && historyData->subscribe(true, onHistory)) historySubscribed = true;
    }
    line("OK SMP_READY MTU=" + String(client->getMTU()));
}
static void enableHistory() {
    if (!ensureJoya()) return;
    if (!authenticated) { line("ERR NOT_AUTHENTICATED"); return; }
    const uint8_t command = 0x74;
    if (!cmdRx->writeValue(&command, 1, true)) { line("ERR HISTORY_ENABLE_FAILED"); return; }
    line("OK HISTORY_ENABLE_SENT");
}
static void discoverHistory() {
    if (!connected() || !authenticated) { line("ERR NOT_AUTHENTICATED"); return; }
    const bool wasSmp = smpReady;
    const bool wasDiag = diagSubscribed;
    const bool wasBattery = batterySubscribed;
    const bool wasMeasurement = measurementSubscribed;
    client->getServices(true);
    clearGatt();
    authenticated = true;
    if (!discoverJoya()) { line("ERR JOYA_GATT_NOT_FOUND"); return; }
    if (!cmdTx->subscribe(true, onJoya)) { line("ERR CMD_SUBSCRIBE_FAILED"); return; }
    cmdSubscribed = true;
    if (wasDiag && diagChr && diagChr->subscribe(true, onDiag)) diagSubscribed = true;
    if (wasBattery && batteryChr && batteryChr->subscribe(true, onBattery)) batterySubscribed = true;
    if (wasMeasurement && measurementChr && measurementChr->subscribe(true, onMeasurement)) measurementSubscribed = true;
    if (wasSmp) {
        NimBLERemoteService* smpService = client->getService(SMP_SERVICE);
        smpChr = smpService ? smpService->getCharacteristic(SMP_CHAR) : nullptr;
        if (smpChr && smpChr->subscribe(true, onSmp)) smpReady = true;
    }
    historyInfo = characteristic(0x5400, 0x5401);
    historyCtrl = characteristic(0x5400, 0x5402);
    historyData = characteristic(0x5400, 0x5403);
    if (!historyInfo || !historyCtrl || !historyData) { line("ERR HISTORY_NOT_FOUND"); return; }
    if (!historyData->subscribe(true, onHistory)) { line("ERR HISTORY_SUBSCRIBE_FAILED"); return; }
    historySubscribed = true;
    line("OK HISTORY_READY MTU=" + String(client->getMTU()));
}
static void writeSmp(const String& data) {
    if (!connected()) { line("ERR NOT_CONNECTED"); return; }
    if (!smpReady || !smpChr) { line("ERR SMP_NOT_READY"); return; }
    uint8_t packet[MAX_SMP_PACKET];
    size_t length = 0;
    if (!decodeHex(data, packet, sizeof(packet), length) || length < 8) { line("ERR SMP_HEX"); return; }
    size_t declared = (size_t(packet[2]) << 8) | packet[3];
    if ((packet[0] != 0 && packet[0] != 2) || length != declared + 8) { line("ERR SMP_HEADER"); return; }
    if (length > size_t(client->getMTU() - 3)) { line("ERR SMP_MTU"); return; }
    // Joya has no SMP RX reassembly; one Write Without Response per full PDU.
    if (!smpChr->writeValue(packet, length, false)) { line("ERR SMP_WRITE_FAILED"); return; }
    line("OK SMP_SENT");
}
static NimBLERemoteCharacteristic* namedCharacteristic(const String& name) {
    if (name == "AUTH") return authRx;
    if (name == "CMD") return cmdRx;
    if (name == "CMD_TX") return cmdTx;
    if (name == "NAME") return nameChr;
    if (name == "DIAG") return diagChr;
    if (name == "HISTORY_INFO") return historyInfo;
    if (name == "HISTORY_CTRL") return historyCtrl;
    if (name == "HISTORY_DATA") return historyData;
    if (name == "BATTERY") return batteryChr;
    if (name == "BATTERY_MEASUREMENT") return measurementChr;
    return nullptr;
}
static void gattWrite(const String& args) {
    if (!ensureJoya()) return;
    int space = args.indexOf(' ');
    if (space < 0) { line("ERR ARGUMENT"); return; }
    String name = args.substring(0, space), data = args.substring(space + 1);
    NimBLERemoteCharacteristic* chr = namedCharacteristic(name);
    if (!chr || !chr->canWrite()) { line("ERR GATT_CHARACTERISTIC"); return; }
    uint8_t bytes[512]; size_t length = 0;
    if (!decodeHex(data, bytes, sizeof(bytes), length)) { line("ERR GATT_HEX"); return; }
    if (length > size_t(client->getMTU() - 3)) { line("ERR GATT_MTU"); return; }
    if (name == "AUTH") {
        if (length != sizeof(appId)) { line("ERR APPID_FORMAT"); return; }
        if (!cmdSubscribed) {
            if (!cmdTx->subscribe(true, onJoya)) { line("ERR AUTH_SUBSCRIBE_FAILED"); return; }
            cmdSubscribed = true;
        }
        authReply = 0;
    }
    if (!chr->writeValue(bytes, length, true)) { line("ERR GATT_WRITE_FAILED"); return; }
    if (name == "AUTH") {
        uint32_t start = millis();
        while (connected() && !authReply && millis() - start < AUTH_TIMEOUT_MS) delay(10);
        if (authReply != 0x05) { line(authReply == 0x06 ? "ERR AUTH_REJECTED" : "ERR AUTH_TIMEOUT"); return; }
        authenticated = true;
        memcpy(appId, bytes, sizeof(appId));
        preferences.putBytes("appid", appId, sizeof(appId));
    }
    line("OK GATT_WRITE " + name);
}
static void gattRead(const String& name) {
    if (!ensureJoya()) return;
    NimBLERemoteCharacteristic* chr = namedCharacteristic(name);
    if (!chr || !chr->canRead()) { line("ERR GATT_CHARACTERISTIC"); return; }
    std::string value = chr->readValue();
    line("GATT_VALUE " + name + " " + (value.empty() ? "EMPTY" : hexBytes(reinterpret_cast<const uint8_t*>(value.data()), value.size())));
}
static void gattSubscribe(const String& name, bool subscribe) {
    if (!ensureJoya()) return;
    NimBLERemoteCharacteristic* chr = namedCharacteristic(name);
    if (!chr || !chr->canNotify()) { line("ERR GATT_CHARACTERISTIC"); return; }
    NimBLERemoteCharacteristic::notify_callback cb = nullptr;
    bool* flag = nullptr;
    if (name == "CMD_TX") { cb = onJoya; flag = &cmdSubscribed; }
    else if (name == "DIAG") { cb = onDiag; flag = &diagSubscribed; }
    else if (name == "HISTORY_DATA") { cb = onHistory; flag = &historySubscribed; }
    else if (name == "BATTERY") { cb = onBattery; flag = &batterySubscribed; }
    else if (name == "BATTERY_MEASUREMENT") { cb = onMeasurement; flag = &measurementSubscribed; }
    else { line("ERR GATT_CHARACTERISTIC"); return; }
    bool ok = subscribe ? chr->subscribe(true, cb) : chr->unsubscribe();
    if (!ok) { line("ERR GATT_SUBSCRIBE_FAILED"); return; }
    *flag = subscribe;
    line(String("OK GATT_") + (subscribe ? "SUB " : "UNSUB ") + name);
}
static void process(String command) {
    command.trim();
    if (command.isEmpty()) return;
    int space = command.indexOf(' ');
    String verb = space < 0 ? command : command.substring(0, space);
    String args = space < 0 ? "" : command.substring(space + 1);
    verb.toUpperCase(); args.trim();
    if (verb == "STATUS") {
        line("STATUS CONNECTED=" + String(connected() ? 1 : 0) + " AUTH=" + String(authenticated ? 1 : 0) +
             " SMP=" + String(smpReady ? 1 : 0) + " MTU=" + String(connected() ? client->getMTU() : 0));
    } else if (verb == "MAC") {
        String candidate = args; candidate.toUpperCase();
        if (candidate.length() != 17) { line("ERR MAC_FORMAT"); return; }
        for (int i = 0; i < 17; ++i) {
            if ((i + 1) % 3 == 0 ? candidate[i] != ':' : !isxdigit(candidate[i])) { line("ERR MAC_FORMAT"); return; }
        }
        disconnectBle(); targetMac = candidate; preferences.putString("mac", targetMac);
        line("OK MAC " + targetMac);
    } else if (verb == "APPID") {
        uint8_t candidate[16]; size_t count = 0;
        if (!decodeHex(args, candidate, sizeof(candidate), count) || count != 16) { line("ERR APPID_FORMAT"); return; }
        memcpy(appId, candidate, 16); preferences.putBytes("appid", appId, 16);
        authenticated = false; smpReady = false;
        line("OK APPID");
    } else if (verb == "LEGACY") {
        if (args != "ON" && args != "OFF") { line("ERR LEGACY_MODE"); return; }
        disconnectBle(); legacy = args == "ON";
        line(legacy ? "OK LEGACY_ON" : "OK LEGACY_OFF");
    } else if (verb == "SCAN") {
        NimBLEScanResults results = NimBLEDevice::getScan()->getResults(SCAN_TIMEOUT_MS, false);
        for (int i = 0; i < results.getCount(); ++i) {
            const NimBLEAdvertisedDevice* device = results.getDevice(i);
            if (device) line("SCAN " + String(device->getAddress().toString().c_str()) + " " + String(device->getName().c_str()));
        }
        NimBLEDevice::getScan()->clearResults(); line("OK SCAN");
    } else if (verb == "CONNECT") connectBle();
    else if (verb == "DISCONNECT") { disconnectBle(); line("OK DISCONNECTED"); }
    else if (verb == "AUTH") authenticate();
    else if (verb == "ENABLE") enableSmp();
    else if (verb == "DISABLE") {
        if (!ensureJoya()) return;
        const uint8_t value = 0x71;
        if (!cmdRx->writeValue(&value, 1, true)) { line("ERR DISABLE_FAILED"); return; }
        smpReady = false; smpChr = nullptr;
        line("OK DISABLE_SENT");
    } else if (verb == "DISCOVER") discoverSmp();
    else if (verb == "ENABLE_HISTORY") enableHistory();
    else if (verb == "DISABLE_HISTORY") {
        if (!ensureJoya() || !authenticated) { line("ERR NOT_AUTHENTICATED"); return; }
        const uint8_t value = 0x75;
        if (!cmdRx->writeValue(&value, 1, true)) { line("ERR HISTORY_DISABLE_FAILED"); return; }
        historyInfo = historyCtrl = historyData = nullptr; historySubscribed = false;
        line("OK HISTORY_DISABLE_SENT");
    }
    else if (verb == "DISCOVER_HISTORY") discoverHistory();
    else if (verb == "SMP") writeSmp(args);
    else if (verb == "STATE") {
        if (!smpReady) { line("ERR SMP_NOT_READY"); return; }
        static uint8_t sequence = 0;
        uint8_t packet[] = {0, 0, 0, 1, 0, 1, sequence++, 0, 0xA0};
        if (!smpChr->writeValue(packet, sizeof(packet), false)) line("ERR SMP_WRITE_FAILED");
        else line("OK SMP_SENT");
    } else if (verb == "GATT_WRITE") gattWrite(args);
    else if (verb == "GATT_READ") gattRead(args);
    else if (verb == "GATT_SUB") gattSubscribe(args, true);
    else if (verb == "GATT_UNSUB") gattSubscribe(args, false);
    else line("ERR UNKNOWN_COMMAND");
}

void setup() {
    Serial.setRxBufferSize(2048);
    Serial.begin(115200);
    serialMutex = xSemaphoreCreateMutex();
    preferences.begin("joya_bridge", false);
    targetMac = preferences.getString("mac", "");
    if (preferences.getBytesLength("appid") == 16) preferences.getBytes("appid", appId, 16);
    else for (uint8_t i = 0; i < 16; ++i) appId[i] = i;
    NimBLEDevice::init("Joya OTA Bridge");
    NimBLEDevice::setMTU(247);
    inputLine.reserve(MAX_LINE);
    line("BRIDGE_READY 115200");
}

void loop() {
    if (unexpectedDisconnect) {
        unexpectedDisconnect = false;
        line("BLE_DISCONNECTED");
    }
    while (Serial.available()) {
        char c = static_cast<char>(Serial.read());
        if (c == '\n') {
            process(inputLine);
            inputLine = "";
        } else if (c != '\r') {
            if (inputLine.length() >= MAX_LINE) {
                inputLine = "";
                line("ERR LINE_TOO_LONG");
            } else inputLine += c;
        }
    }
    delay(2);
}
