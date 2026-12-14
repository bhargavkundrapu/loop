# LOOP 2.0 — Known Limitations & Disclaimers

1. **Assistive MVP Disclaimer:** LOOP is an assistive MVP and may mistranslate signs. It is not a replacement for a qualified ISL interpreter in medical, legal, or emergency situations.
2. **Vocabulary Scope:** The default pretrained checkpoint (`include50_no_cnn_transformer_small.pth`) supports 50 verified INCLUDE-50 ISL signs. Signs outside this vocabulary are rejected as `UNCERTAIN` ("Sign not confidently recognized").
3. **3D Avatar Motion Coverage:** Verified keyframed 3D bone-rotation clips are currently provided for core greetings/basic signs (`hello`, `thankyou`, `goodmorning`, `good`, `i`, `house`). Other signs are explicitly marked as lacking a 3D motion clip rather than fabricating arbitrary animations.
4. **MediaPipe Browser Assets:** `@mediapipe/tasks-vision` loads its WASM and `.task` model files from public jsDelivr/Google Storage CDNs on first camera start (no API key or payment required).
5. **Browser Speech Recognition:** Web Speech API (`SpeechRecognition`) is supported in Chrome/Edge; unsupported browsers automatically fall back to typed English input.
