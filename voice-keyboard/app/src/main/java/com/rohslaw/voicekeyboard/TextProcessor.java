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
        return c == '.' || c == ',' || c == '?' || c == '!' || c == '\n';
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
