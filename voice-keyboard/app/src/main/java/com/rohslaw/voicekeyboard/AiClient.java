package com.rohslaw.voicekeyboard;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

/** AI 교정: 사용자가 설정에서 켜고 자기 API 키를 넣었을 때만, ☰ → ✨ AI 교정을 누른 글을 보낸다. */
final class AiClient {

    private AiClient() {
    }

    private static final String SYSTEM =
            "당신은 한국어 맞춤법 교정기입니다. 사용자가 보낸 글의 오타, 맞춤법, 띄어쓰기만 바로잡으세요. "
                    + "뜻, 말투(존댓말·반말), 문장 순서, 줄바꿈, 이모티콘, 영어 낱말, 숫자는 그대로 두세요. "
                    + "설명이나 따옴표 없이 고친 글만 그대로 출력하세요. 고칠 곳이 없으면 받은 글을 그대로 출력하세요.";

    static String correct(String apiKey, String model, String text) throws Exception {
        JSONObject body = new JSONObject();
        body.put("model", model);
        body.put("max_tokens", Math.min(4096, 200 + text.length() * 3));
        body.put("system", SYSTEM);
        JSONArray messages = new JSONArray();
        JSONObject user = new JSONObject();
        user.put("role", "user");
        user.put("content", text);
        messages.put(user);
        body.put("messages", messages);

        HttpURLConnection c = (HttpURLConnection) new URL("https://api.anthropic.com/v1/messages").openConnection();
        c.setConnectTimeout(8000);
        c.setReadTimeout(30000);
        c.setRequestMethod("POST");
        c.setDoOutput(true);
        c.setRequestProperty("content-type", "application/json");
        c.setRequestProperty("x-api-key", apiKey);
        c.setRequestProperty("anthropic-version", "2023-06-01");
        try (OutputStream out = c.getOutputStream()) {
            out.write(body.toString().getBytes(StandardCharsets.UTF_8));
        }
        int code = c.getResponseCode();
        String resp = read(code >= 400 ? c.getErrorStream() : c.getInputStream());
        c.disconnect();
        if (code == 401) throw new Exception("API 키가 올바르지 않습니다");
        if (code == 429) throw new Exception("요청이 많아 잠시 뒤 다시 해 주세요");
        if (code >= 400) throw new Exception("서버 오류 " + code);
        JSONObject o = new JSONObject(resp);
        JSONArray content = o.getJSONArray("content");
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < content.length(); i++) {
            JSONObject part = content.getJSONObject(i);
            if ("text".equals(part.optString("type"))) sb.append(part.optString("text"));
        }
        String fixed = sb.toString();
        if (fixed.isEmpty()) throw new Exception("빈 응답");
        // 앞뒤 공백·줄바꿈은 원래 글을 따른다.
        String lead = text.substring(0, text.length() - text.replaceAll("^\\s+", "").length());
        String trail = text.substring(text.replaceAll("\\s+$", "").length());
        return lead + fixed.trim() + trail;
    }

    private static String read(InputStream in) throws Exception {
        if (in == null) return "";
        try (InputStream is = in) {
            ByteArrayOutputStream buf = new ByteArrayOutputStream();
            byte[] b = new byte[8192];
            int n;
            while ((n = is.read(b)) > 0) buf.write(b, 0, n);
            return buf.toString("UTF-8");
        }
    }
}
