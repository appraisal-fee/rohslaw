package com.rohslaw.voicekeyboard;

import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** 음성 인식 결과를 다듬는다: 용어 교정 사전 적용, 말로 한 문장부호·줄바꿈 변환. */
public final class TextProcessor {

    private TextProcessor() {}

    private static final Pattern P_PARAGRAPH =
            Pattern.compile("[ \\t]*(?:문단\\s?바꿈|새\\s?문단)(?![가-힣])[ \\t]*");
    private static final Pattern P_NEWLINE =
            Pattern.compile("[ \\t]*(?:줄\\s?바꿈)(?![가-힣])[ \\t]*");
    private static final Pattern P_MARK =
            Pattern.compile("[ \\t]*(마침표|쉼표|물음표|느낌표)(?![가-힣])");
    /** 말로 넣는 기호·이모지: {말 (정규식), 넣을 글}. 앞뒤 낱말에 조사가 붙으면(괄호를 등) 글자 그대로 둔다. */
    private static final String[][] SYMBOLS = {
            {"괄호\\s?열고", "("}, {"괄호\\s?닫고", ")"},
            {"큰\\s?따옴표\\s?열고|따옴표\\s?열고", "\u201C"}, {"큰\\s?따옴표\\s?닫고|따옴표\\s?닫고", "\u201D"},
            {"작은\\s?따옴표\\s?열고", "\u2018"}, {"작은\\s?따옴표\\s?닫고", "\u2019"},
            {"물결표", "~"}, {"가운뎃점", "·"}, {"쌍점|콜론", ":"}, {"빗금|슬래시", "/"},
            {"(?:웃는\\s?얼굴|스마일)\\s?(?:이모지|이모티콘)", "😊"}, {"하트\\s?(?:이모지|이모티콘)", "❤️"},
            {"엄지\\s?척\\s?(?:이모지|이모티콘)", "👍"}, {"우는\\s?얼굴\\s?(?:이모지|이모티콘)", "😢"},
            {"박수\\s?(?:이모지|이모티콘)", "👏"}, {"감사\\s?(?:이모지|이모티콘)", "🙏"},
    };
    private static final Pattern[] SYMBOL_P = new Pattern[SYMBOLS.length];
    static {
        for (int i = 0; i < SYMBOLS.length; i++) {
            SYMBOL_P[i] = Pattern.compile("(?<![가-힣])(?:" + SYMBOLS[i][0] + ")(?![가-힣])");
        }
    }

    /** 추임새: 따로 떨어져 있을 때만 뺀다 ('음악', '어머니', '저기 있는' 처럼 이어진 말은 그대로). */
    private static final Pattern P_FILLER = Pattern.compile(
            "(?<=^|[\\s,.?!])(?:음+|으+음+|어+|으+|에+|아+)(?:\\s*,)?(?=\\s|$)");
    /** 뜻이 있을 수도 있는 말(저기 있는, 그러니까 ~해서)은 문장 맨 앞·쉼표 뒤에 홀로 올 때만 뺀다. */
    private static final Pattern P_FILLER_START = Pattern.compile(
            "(?:(?<=^)|(?<=[,.?!]\\s?))\\s*(?:저기요?|그러니까요?|그니까|뭐랄까|뭐지)(?:\\s*,)?(?=\\s)");

    /** "음…", "어", "그러니까" 같은 추임새를 뺀다. 문장 맨 앞이거나 쉼표 뒤에 홀로 올 때만. */
    public static String stripFillers(String s) {
        if (s == null || s.isEmpty()) return s == null ? "" : s;
        String out = P_FILLER.matcher(s).replaceAll("");
        for (int i = 0; i < 2; i++) {       // "음 그러니까" 처럼 겹치면 두 번
            out = out.replaceAll("^[ \\t]+", "");
            out = P_FILLER_START.matcher(out).replaceAll("");
            out = P_FILLER.matcher(out).replaceAll("");
        }
        out = out.replaceAll("[ \\t]{2,}", " ").replaceAll("^[ \\t]+", "").replaceAll("[ \\t]+([.,?!])", "$1");
        return out.trim().isEmpty() ? s : out;
    }

    /**
     * @param raw   인식된 원문
     * @param dict  교정 사전. 각 원소는 {잘못 인식되는 말, 바꿀 말}
     * @param punct 말로 한 문장부호·줄바꿈을 기호로 바꿀지 여부
     */
    public static String apply(String raw, List<String[]> dict, boolean punct) {
        if (raw == null) return "";
        String s = raw.trim();
        if (s.isEmpty()) return "";

        if (dict != null && !dict.isEmpty()) {
            List<String[]> sorted = new ArrayList<>(dict);
            Collections.sort(sorted, new Comparator<String[]>() {
                @Override
                public int compare(String[] a, String[] b) {
                    return compact(b[0]).length() - compact(a[0]).length();
                }
            });
            for (String[] pair : sorted) {
                Pattern p = toPattern(pair[0]);
                if (p == null) continue;
                String to = pair[1] == null ? "" : pair[1];
                s = p.matcher(s).replaceAll(Matcher.quoteReplacement(to));
            }
        }

        if (punct) {
            s = P_PARAGRAPH.matcher(s).replaceAll("\n\n");
            s = P_NEWLINE.matcher(s).replaceAll("\n");
            Matcher m = P_MARK.matcher(s);
            StringBuffer sb = new StringBuffer();
            while (m.find()) {
                m.appendReplacement(sb, Matcher.quoteReplacement(symbol(m.group(1))));
            }
            m.appendTail(sb);
            s = sb.toString();
            for (int k = 0; k < SYMBOL_P.length; k++) {
                s = SYMBOL_P[k].matcher(s).replaceAll(Matcher.quoteReplacement(SYMBOLS[k][1]));
            }
            // 여는 기호 뒤·닫는 기호 앞 빈칸은 붙인다: "( 혈압 )" → "(혈압)"
            s = s.replaceAll("([(\u201C\u2018])[ \\t]+", "$1").replaceAll("[ \\t]+([)\u201D\u2019:])", "$1");
        }

        // 맨 앞의 불필요한 빈칸만 정리한다 (줄바꿈은 그대로 둔다).
        int i = 0;
        while (i < s.length() && (s.charAt(i) == ' ' || s.charAt(i) == '\t')) i++;
        return s.substring(i);
    }

    /** 앞 글자와 붙여 써야 하는 문자로 시작하는지 (문장부호·줄바꿈). */
    public static boolean startsAttached(String s) {
        if (s == null || s.isEmpty()) return true;
        char c = s.charAt(0);
        return c == '.' || c == ',' || c == '?' || c == '!' || c == '\n' || c == ')' || c == '\u201D'
                || c == '\u2019' || c == ':';
    }

    /** 글 끝에서 사전의 말을 찾는 패턴 (타이핑 교정용). 띄어쓰기 규칙은 말로 입력할 때와 같다. */
    public static Pattern endPattern(String from) {
        Pattern p = toPattern(from);
        if (p == null) return null;
        return Pattern.compile("(?:" + p.pattern() + ")$", p.flags());
    }

    private static String symbol(String word) {
        switch (word) {
            case "마침표": return ".";
            case "쉼표":   return ",";
            case "물음표": return "?";
            default:       return "!";
        }
    }

    private static String compact(String s) {
        return s == null ? "" : s.replaceAll("\\s+", "");
    }

    /**
     * 사전의 '잘못 인식되는 말'을 찾는 패턴.
     * 세 글자 이상이면 띄어쓰기가 달라도 찾고, 두 글자 이하면 적힌 그대로만 찾는다.
     */
    private static Pattern toPattern(String from) {
        if (from == null) return null;
        String trimmed = from.trim();
        if (trimmed.isEmpty()) return null;
        String c = compact(trimmed);
        int flags = Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE;
        if (c.length() <= 2) {
            return Pattern.compile(Pattern.quote(trimmed), flags);
        }
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < c.length(); i++) {
            if (i > 0) sb.append("[ \\t]*");
            sb.append(Pattern.quote(String.valueOf(c.charAt(i))));
        }
        return Pattern.compile(sb.toString(), flags);
    }
}
