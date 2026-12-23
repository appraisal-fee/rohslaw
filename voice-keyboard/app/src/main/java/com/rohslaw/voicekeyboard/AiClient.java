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

    static final int FIX = 0, POLISH = 1, MAIL = 2, KAKAO = 3, ENGLISH = 4, JAPANESE = 5;
    private static final String KEEP = " 글 속 ⟦1⟧ 같은 표시는 가려 둔 개인정보이니 바꾸지 말고 그 자리에 그대로 두세요. "
            + "설명이나 따옴표 없이 결과 글만 출력하세요.";
    private static final String[] PROMPTS = {
            SYSTEM + KEEP,
            "당신은 한국어 글 다듬기 도우미입니다. 말로 받아 적은 글을 읽기 좋은 문어체 문장으로 다듬으세요. "
                    + "'음', '어', '그러니까', '저기' 같은 추임새와 같은 말 되풀이는 빼고, 맞춤법·띄어쓰기·문장부호를 바로잡으세요. "
                    + "뜻과 사실(숫자·이름·날짜·약 이름·용어)은 바꾸거나 더하지 말고, 존댓말·반말은 원래대로 두세요." + KEEP,
            "당신은 업무 글쓰기 도우미입니다. 받은 글을 정중한 업무 메일·공문 말투(합니다·드립니다)로 다듬으세요. "
                    + "추임새는 빼고, 뜻과 사실(숫자·이름·날짜·용어)은 바꾸거나 더하지 마세요. 인사말이나 서명을 새로 붙이지 마세요." + KEEP,
            "당신은 메신저 글쓰기 도우미입니다. 받은 글을 카카오톡에 보내기 좋은 짧고 부드러운 말투(해요체)로 다듬으세요. "
                    + "추임새는 빼고, 뜻과 사실은 바꾸거나 더하지 마세요. 이모티콘은 원래 있던 것만 두세요." + KEEP,
            "You are a translator. Translate the user's Korean text into natural English. Keep numbers, names, dates, "
                    + "drug names and medical terms accurate; do not add or omit facts. Drop Korean filler words. "
                    + "Leave markers like ⟦1⟧ exactly where they are. Output only the translation, no notes or quotes.",
            "あなたは翻訳者です。ユーザーの韓国語の文章を自然な日本語に翻訳してください。数字・名前・日付・薬の名前・医学用語は正確に保ち、"
                    + "事実を足したり省いたりしないでください。⟦1⟧のような印はそのままの位置に残してください。訳文だけを出力してください。",
    };

    static String busyText(int mode) {
        switch (mode) {
            case POLISH: return "✍ AI가 다듬는 중…";
            case MAIL: return "📧 AI가 메일체로 바꾸는 중…";
            case KAKAO: return "💬 AI가 바꾸는 중…";
            case ENGLISH: return "🌐 AI가 영어로 옮기는 중…";
            case JAPANESE: return "🌐 AI가 일본어로 옮기는 중…";
            default: return "✨ AI가 고치는 중…";
        }
    }

    // 주민등록번호·휴대폰·전화번호·긴 숫자(등록번호 등)는 보내기 전에 ⟦n⟧으로 가리고, 받은 뒤 되돌린다.
    private static final java.util.regex.Pattern PRIVATE = java.util.regex.Pattern.compile(
            "\\d{6}\\s?-\\s?[1-8]\\d{6}|01[016789][-\\s.]?\\d{3,4}[-\\s.]?\\d{4}|0\\d{1,2}[-\\s.]\\d{3,4}[-\\s.]\\d{4}|\\d{8,}");

    /** mode에 따라 교정·다듬기·메일체·카톡체·영어·일본어로 바꾼다. */
    static String transform(String apiKey, String model, String text, int mode) throws Exception {
        java.util.List<String> hidden = new java.util.ArrayList<>();
        java.util.regex.Matcher m = PRIVATE.matcher(text);
        StringBuffer sb = new StringBuffer();
        while (m.find()) {
            hidden.add(m.group());
            m.appendReplacement(sb, "⟦" + hidden.size() + "⟧");
        }
        m.appendTail(sb);
        String out = send(apiKey, model, sb.toString(), PROMPTS[Math.max(0, Math.min(PROMPTS.length - 1, mode))]);
        for (int i = 0; i < hidden.size(); i++) {
            out = out.replace("⟦" + (i + 1) + "⟧", hidden.get(i));
        }
        return out;
    }

    static String correct(String apiKey, String model, String text) throws Exception {
        return send(apiKey, model, text, SYSTEM);
    }

    private static String send(String apiKey, String model, String text, String system) throws Exception {
        JSONObject body = new JSONObject();
        body.put("model", model);
        body.put("max_tokens", Math.min(4096, 200 + text.length() * 3));
        body.put("system", system);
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
