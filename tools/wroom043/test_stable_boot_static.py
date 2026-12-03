#!/usr/bin/env python3
"""Read-only static invariants for 0.0.43; full compile is separate CI."""
from pathlib import Path
fw=Path('wroom/firmware/firmware.ino').read_text(encoding='utf-8')
v=Path('wroom/firmware/version.h').read_text(encoding='utf-8')
p=Path('wroom/firmware/voice_poll_s3.h').read_text(encoding='utf-8')
assert '0.0.43' in v
assert 'VOICE_STABLE_BOOT:' in fw
assert 'VOICE_STABLE_RECOVERY_BASE:' in fw
assert 'voiceStablePilot' in fw and 'voiceStableBootConfirmed' in fw
assert 'voiceLabNextBootBaseArmed=(esp_ota_set_boot_partition(a)==ESP_OK)' in fw
assert 'uint32_t(millis()-voiceStableStartMs)>=60000' in fw
assert 'faceDisplayEnabled.load() && faceFrames.load()>=100' in fw
assert 'ESP.getFreeHeap()>90000 && voiceS3HttpOK>=25' in fw
assert 'uint32_t(millis()-voiceS3LastMs)<=2500' in fw
assert 'voiceStableConfirmAttempts<3' in fw
assert 'voiceStableNextConfirmAt=millis()+5000' in fw
assert 'const esp_partition_t* boot=esp_ota_get_boot_partition()' in fw
assert 'esp_ota_set_boot_partition(candidate)==ESP_OK' in fw
assert 'voiceLabNextBootBaseArmed=false;' in fw
assert '192.168.0.24' not in p and 'MDNS.queryHost("botizin-s3")' in p
assert '/botizin/v1/hello' in p and '/botizin/v1/face-state' in p
assert 'XIAOZHI_REAL' in p and 'voiceValidProtocol(root)' in p
assert 'voiceDropS3Peer()' in p and 'voiceS3SequenceSeen' in p
assert 'voiceS3RequestTimeoutMs = 800' in p
assert 'http.setConnectTimeout(voiceS3RequestTimeoutMs)' in p and 'http.setTimeout(voiceS3RequestTimeoutMs)' in p
assert 'voiceS3MdnsFail' in p and 'voiceS3HelloFail' in p
assert 'voiceSync.receive(mode,millis())' in p
print('BOTIZIN_WROOM043_STABLE_GUARDS_OK')
