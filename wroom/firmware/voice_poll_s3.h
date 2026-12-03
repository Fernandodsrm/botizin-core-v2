#pragma once
// BOTIZIN WROOM <= S3 Face-Link v1 prototype (read-only, no direct Bluetooth).
// S3 discovery by mDNS, never a hardcoded IP. All network failures fall back
// to the WROOM's autonomous face. Experimental: requires S3 /botizin/v1/*.
#include <WiFi.h>
#include <ESPmDNS.h>
#include <HTTPClient.h>
#include <cJSON.h>
#include "voice_sync_state.h"

static uint32_t voiceS3NextPollAt = 0;
static uint32_t voiceS3HttpOK = 0;
static uint32_t voiceS3HttpFail = 0;
static uint32_t voiceS3MdnsFail = 0;
static uint32_t voiceS3HelloFail = 0;
static uint32_t voiceS3StateHttpFail = 0;
static uint32_t voiceS3StateJsonFail = 0;
static uint32_t voiceS3LastMs = 0;
static constexpr uint32_t voiceS3PollPeriodMs = 850;
static constexpr uint32_t voiceS3DiscoverPeriodMs = 5000;
static constexpr uint32_t voiceS3RequestTimeoutMs = 800;
static uint32_t voiceS3NextDiscoverAt = 0;
static IPAddress voiceS3Address;
static String voiceS3BootId;
static String voiceS3DeviceId;
static uint32_t voiceS3Sequence = 0;
static bool voiceS3SequenceSeen = false;
static uint8_t voiceS3Failures = 0;
// Shared short OLED text: never save transcript in flash or NVS.
static portMUX_TYPE voiceCaptionMux=portMUX_INITIALIZER_UNLOCKED;
static char voiceCaption[22]={0};
static uint32_t voiceCaptionAt=0;
static void voiceSetCaption(const char *source,uint32_t now){
  char local[22]={0};
  if(source) {
    size_t n=0;
    for(const unsigned char *p=(const unsigned char*)source;*p && n<20;++p){
      if(*p>=32 && *p<=126 && *p!='"' && *p!='\\')local[n++]=char(*p);
    }
  }
  portENTER_CRITICAL(&voiceCaptionMux);
  memcpy(voiceCaption,local,sizeof(local));
  voiceCaptionAt=local[0]?now:0;
  portEXIT_CRITICAL(&voiceCaptionMux);
}
static void voiceGetCaption(char out[22],uint32_t now){
  portENTER_CRITICAL(&voiceCaptionMux);
  if(voiceCaptionAt && (uint32_t)(now-voiceCaptionAt)<=4000)
    memcpy(out,voiceCaption,22);
  else out[0]=0;
  portEXIT_CRITICAL(&voiceCaptionMux);
}

static bool voiceFieldText(cJSON *obj, const char *name, const char *expected) {
  cJSON *v = cJSON_GetObjectItemCaseSensitive(obj, name);
  return cJSON_IsString(v) && v->valuestring && strcmp(v->valuestring, expected) == 0;
}
static bool voiceValidProtocol(cJSON *obj) {
  cJSON *p = cJSON_GetObjectItemCaseSensitive(obj, "protocol");
  cJSON *major = cJSON_GetObjectItemCaseSensitive(p, "major");
  cJSON *minor = cJSON_GetObjectItemCaseSensitive(p, "minor");
  return cJSON_IsObject(p) && cJSON_IsNumber(major) && major->valuedouble == 1 &&
         cJSON_IsNumber(minor) && minor->valuedouble >= 0 && minor->valuedouble <= 255;
}
static bool voiceParseS3Hello(const String &json, String &device, String &boot) {
  cJSON *root = cJSON_ParseWithLength(json.c_str(), json.length());
  if (!root) return false;
  cJSON *id = cJSON_GetObjectItemCaseSensitive(root, "device_id");
  cJSON *bid = cJSON_GetObjectItemCaseSensitive(root, "boot_id");
  cJSON *protocol = cJSON_GetObjectItemCaseSensitive(root, "protocol");
  cJSON *caps = cJSON_GetObjectItemCaseSensitive(root, "capabilities");
  bool capFound = false;
  if (cJSON_IsArray(caps)) {
    cJSON *entry = nullptr;
    cJSON_ArrayForEach(entry, caps) {
      if (cJSON_IsString(entry) && entry->valuestring &&
          strcmp(entry->valuestring, "face-state-v1") == 0) capFound = true;
    }
  }
  const bool ok = voiceFieldText(root,"product","botizin") &&
      voiceFieldText(root,"device_type","s3") &&
      voiceFieldText(protocol,"name","face-link") && voiceValidProtocol(root) &&
      cJSON_IsString(id) && id->valuestring && strlen(id->valuestring)>0 &&
      strlen(id->valuestring)<=64 && cJSON_IsString(bid) && bid->valuestring &&
      strlen(bid->valuestring)>0 && strlen(bid->valuestring)<=64 && capFound;
  if (ok) { device=id->valuestring; boot=bid->valuestring; }
  cJSON_Delete(root);
  return ok;
}
static bool voiceParseS3Face(const String &json, const String &boot,
                             uint32_t oldSeq, bool hadSeq,
                             uint32_t &seq, uint8_t &mode, char caption[22]) {
  cJSON *root = cJSON_ParseWithLength(json.c_str(),json.length());
  if (!root) return false;
  cJSON *state = cJSON_GetObjectItemCaseSensitive(root,"state");
  cJSON *connected = cJSON_GetObjectItemCaseSensitive(root,"session_active");
  cJSON *sequence = cJSON_GetObjectItemCaseSensitive(root,"seq");
  cJSON *ttl = cJSON_GetObjectItemCaseSensitive(root,"ttl_ms");
  cJSON *schema = cJSON_GetObjectItemCaseSensitive(root,"schema");
  cJSON *text = cJSON_GetObjectItemCaseSensitive(root,"text");
  cJSON *bootField = cJSON_GetObjectItemCaseSensitive(root,"boot_id");
  const bool sequenceOk = cJSON_IsNumber(sequence) && sequence->valuedouble>=0 &&
      sequence->valuedouble<=4294967295.0 &&
      sequence->valuedouble==(double)(uint32_t)sequence->valuedouble;
  bool ok = cJSON_IsObject(root) && voiceFieldText(root,"origin","XIAOZHI_REAL") &&
      voiceValidProtocol(root) && cJSON_IsNumber(schema) && schema->valuedouble==1 &&
      cJSON_IsString(bootField) && bootField->valuestring &&
      boot.equals(bootField->valuestring) && cJSON_IsBool(connected) &&
      cJSON_IsString(state) && state->valuestring && sequenceOk &&
      cJSON_IsNumber(ttl) && ttl->valuedouble>=500 && ttl->valuedouble<=4000;
  if (ok) {
    seq=(uint32_t)sequence->valuedouble;
    uint32_t diff=seq-oldSeq;
    if (hadSeq && (diff==0 || diff>=0x80000000u)) ok=false;
    if (strcmp(state->valuestring,"idle")==0) mode=3;
    else if(strcmp(state->valuestring,"connecting")==0) mode=4;
    else if(strcmp(state->valuestring,"listening")==0) mode=5;
    else if(strcmp(state->valuestring,"speaking")==0) mode=6;
    else if(strcmp(state->valuestring,"disconnected")==0 ||
            strcmp(state->valuestring,"error")==0) mode=0;
    else ok=false;
    if (!cJSON_IsTrue(connected)) mode=0;
    caption[0]=0;
    if(cJSON_IsObject(text)){
      cJSON *value=cJSON_GetObjectItemCaseSensitive(text,"value");
      cJSON *kind=cJSON_GetObjectItemCaseSensitive(text,"kind");
      if(cJSON_IsString(value) && value->valuestring &&
         cJSON_IsString(kind) && kind->valuestring &&
         (strcmp(kind->valuestring,"status")==0 ||
          strcmp(kind->valuestring,"user")==0 ||
          strcmp(kind->valuestring,"assistant")==0)){
        size_t len=strlen(value->valuestring);
        if(len<=48){
          size_t n=0;
          for(const unsigned char *p=(const unsigned char*)value->valuestring;
              *p && n<20;++p){
            if(*p>=32 && *p<=126 && *p!='"' && *p!='\\')
              caption[n++]=char(*p);
          }
          caption[n]=0;
        }
      }
    }
  }
  cJSON_Delete(root);
  return ok;
}
static bool voiceGetS3Json(const IPAddress &ip, const char* path,
                            size_t maxBytes, String &body) {
  WiFiClient socket;
  socket.setTimeout(voiceS3RequestTimeoutMs);
  HTTPClient http;
  http.setConnectTimeout(voiceS3RequestTimeoutMs);
  http.setTimeout(voiceS3RequestTimeoutMs);
  const String url = "http://" + ip.toString() + path;
  if (!http.begin(socket,url)) return false;
  http.addHeader("Connection","close");
  const int code=http.GET();
  const int len=http.getSize();
  bool ok=code==200 && len>0 && len<=(int)maxBytes;
  if (ok) { body=http.getString(); ok=body.length()>=1 && body.length()<=maxBytes; }
  http.end();
  return ok;
}
static void voiceDropS3Peer() {
  voiceS3Address = IPAddress();
  voiceS3BootId = "";
  voiceS3DeviceId = "";
  voiceS3SequenceSeen = false;
  voiceS3Failures = 0;
  voiceSetCaption(nullptr,millis());
}
static bool voiceDiscoverS3(uint32_t now) {
  if ((int32_t)(now-voiceS3NextDiscoverAt)<0) return false;
  voiceS3NextDiscoverAt=now+voiceS3DiscoverPeriodMs;
  // MDNS.queryHost is a read-only hostname query; never accepts redirect URLs.
  IPAddress ip = MDNS.queryHost("botizin-s3");
  if (!ip || ip==WiFi.localIP()) { ++voiceS3MdnsFail; return false; }
  String json, device, boot;
  if (!voiceGetS3Json(ip,"/botizin/v1/hello",1024,json) ||
      !voiceParseS3Hello(json,device,boot)) { ++voiceS3HelloFail; return false; }
  if (voiceS3DeviceId.length() && voiceS3DeviceId!=device) return false;
  voiceS3Address=ip;
  voiceS3DeviceId=device;
  voiceS3BootId=boot;
  voiceS3SequenceSeen=false;
  voiceS3Failures=0;
  return true;
}
static void voicePollS3Status() {
  const uint32_t now=millis();
  if ((int32_t)(now-voiceS3NextPollAt)<0) return;
  voiceS3NextPollAt=now+voiceS3PollPeriodMs;
  if(WiFi.status()!=WL_CONNECTED) {
    voiceDropS3Peer();return;
  }
  if (!voiceS3Address && !voiceDiscoverS3(now)) return;
  String json;
  uint8_t mode=0;
  uint32_t seq=0;
  char caption[22]={0};
  const bool httpOk=voiceGetS3Json(voiceS3Address,"/botizin/v1/face-state",384,json);
  const bool jsonOk=httpOk && voiceParseS3Face(json,voiceS3BootId,voiceS3Sequence,
                         voiceS3SequenceSeen,seq,mode,caption);
  if(jsonOk) {
    voiceS3Sequence=seq;
    voiceS3SequenceSeen=true;
    voiceS3Failures=0;
    if(mode) voiceSync.receive(mode,millis());
    voiceSetCaption(mode?caption:nullptr,millis());
    // No session: do not refresh voice overlay; original face returns by TTL.
    ++voiceS3HttpOK;
    voiceS3LastMs=millis();
  } else {
    ++voiceS3HttpFail;
    if(!httpOk)++voiceS3StateHttpFail;else ++voiceS3StateJsonFail;
    if (++voiceS3Failures>=3) voiceDropS3Peer();
  }
}
