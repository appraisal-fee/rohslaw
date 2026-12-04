package com.rohslaw.voicekeyboard;

import java.util.ArrayList;
import java.util.List;

/**
 * 한글 조합: 입력된 자모(호환 자모) 목록을 글자로 모은다.
 * 천지인 모음 획(ㅣ·ㆍ·ㅡ)을 모음으로 바꾸는 표와 자음 돌림(ㄱ→ㅋ→ㄲ)도 여기 둔다.
 */
public final class Hangul {

    private Hangul() {}

    static final String CHO = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ";
    static final String JUNG = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ";
    static final String JONG = "\0ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ";

    private static final String[][] VOWEL_PAIRS = {
            {"ㅗㅏ", "ㅘ"}, {"ㅗㅐ", "ㅙ"}, {"ㅗㅣ", "ㅚ"}, {"ㅜㅓ", "ㅝ"}, {"ㅜㅔ", "ㅞ"}, {"ㅜㅣ", "ㅟ"}, {"ㅡㅣ", "ㅢ"},
    };
    private static final String[][] JONG_PAIRS = {
            {"ㄱㅅ", "ㄳ"}, {"ㄴㅈ", "ㄵ"}, {"ㄴㅎ", "ㄶ"}, {"ㄹㄱ", "ㄺ"}, {"ㄹㅁ", "ㄻ"}, {"ㄹㅂ", "ㄼ"},
            {"ㄹㅅ", "ㄽ"}, {"ㄹㅌ", "ㄾ"}, {"ㄹㅍ", "ㄿ"}, {"ㄹㅎ", "ㅀ"}, {"ㅂㅅ", "ㅄ"},
    };

    /** 천지인 모음 획: I=ㅣ, A=ㆍ, U=ㅡ. 아직 모음이 되지 않은 획은 ㆍ·ᆢ로 보인다. */
    private static final String[][] CJI_VOWELS = {
            {"I", "ㅣ"}, {"A", "ㆍ"}, {"U", "ㅡ"}, {"AA", "ᆢ"},
            {"IA", "ㅏ"}, {"IAA", "ㅑ"}, {"AI", "ㅓ"}, {"AAI", "ㅕ"},
            {"AU", "ㅗ"}, {"AAU", "ㅛ"}, {"UA", "ㅜ"}, {"UAA", "ㅠ"}, {"UI", "ㅢ"},
            {"IAI", "ㅐ"}, {"IAAI", "ㅒ"}, {"AII", "ㅔ"}, {"AAII", "ㅖ"},
            {"AUI", "ㅚ"}, {"AUIA", "ㅘ"}, {"AUIAI", "ㅙ"},
            {"UAI", "ㅟ"}, {"UAAI", "ㅝ"}, {"UAAII", "ㅞ"},
    };

    /** 천지인 자음 키: 같은 키를 누를 때마다 돌아가며 바뀐다. */
    public static final String[] CJI_CONSONANTS = {"ㄱㅋㄲ", "ㄴㄹ", "ㄷㅌㄸ", "ㅂㅍㅃ", "ㅅㅎㅆ", "ㅈㅊㅉ", "ㅇㅁ"};

    /** 천지인 모음 획 묶음을 모음 하나로. 표에 없으면 0. */
    public static char cjiVowel(String strokes) {
        for (String[] v : CJI_VOWELS) if (v[0].equals(strokes)) return v[1].charAt(0);
        return 0;
    }

    public static boolean isConsonant(char c) {
        return CHO.indexOf(c) >= 0 || (c != 0 && JONG.indexOf(c) > 0);
    }

    public static boolean isVowel(char c) {
        return JUNG.indexOf(c) >= 0;
    }

    private static char pair(String[][] table, char a, char b) {
        String key = "" + a + b;
        for (String[] p : table) if (p[0].equals(key)) return p[1].charAt(0);
        return 0;
    }

    private static boolean canBeJong(char c) {
        return c != 0 && JONG.indexOf(c) > 0;
    }

    /** 조합된 글자 하나와, 그 글자를 이룬 자모가 목록에서 차지하는 자리. */
    public static final class Syllable {
        public final String text;
        public final int start;
        public final int end; // 끝 자리(포함하지 않음)

        Syllable(String text, int start, int end) {
            this.text = text;
            this.start = start;
            this.end = end;
        }
    }

    /** 자모 목록을 글자로 모은다. */
    public static List<Syllable> compose(List<Character> jamos) {
        List<Syllable> out = new ArrayList<>();
        char cho = 0, jung = 0, jong = 0;
        int start = 0, jongFirstAt = -1, jongSecondAt = -1;
        char jongFirst = 0;

        for (int i = 0; i < jamos.size(); i++) {
            char c = jamos.get(i);
            boolean empty = cho == 0 && jung == 0;
            if (isConsonant(c) && CHO.indexOf(c) >= 0) {
                if (empty) {
                    cho = c;
                    start = i;
                } else if (jung == 0) {
                    out.add(make(cho, 0, 0, start, i));
                    cho = c;
                    start = i;
                } else if (jong == 0) {
                    if (cho != 0 && canBeJong(c)) {
                        jong = c;
                        jongFirst = c;
                        jongFirstAt = i;
                        jongSecondAt = -1;
                    } else {
                        out.add(make(cho, jung, 0, start, i));
                        cho = c;
                        jung = 0;
                        start = i;
                    }
                } else {
                    char both = jongSecondAt < 0 ? pair(JONG_PAIRS, jong, c) : 0;
                    if (both != 0) {
                        jong = both;
                        jongSecondAt = i;
                    } else {
                        out.add(make(cho, jung, jong, start, i));
                        cho = c;
                        jung = 0;
                        jong = 0;
                        start = i;
                    }
                }
            } else if (isVowel(c)) {
                if (jong != 0) {
                    // 받침이 다음 글자의 첫소리로 넘어간다.
                    char moved;
                    int movedAt;
                    char keep;
                    if (jongSecondAt >= 0) {
                        moved = jamos.get(jongSecondAt);
                        movedAt = jongSecondAt;
                        keep = jongFirst;
                    } else {
                        moved = jong;
                        movedAt = jongFirstAt;
                        keep = 0;
                    }
                    out.add(make(cho, jung, keep, start, movedAt));
                    cho = moved;
                    jung = c;
                    jong = 0;
                    start = movedAt;
                } else if (jung != 0) {
                    char both = pair(VOWEL_PAIRS, jung, c);
                    if (both != 0) {
                        jung = both;
                    } else {
                        out.add(make(cho, jung, 0, start, i));
                        cho = 0;
                        jung = c;
                        start = i;
                    }
                } else {
                    if (empty) start = i;
                    jung = c;
                }
            } else {
                if (!empty) out.add(make(cho, jung, jong, start, i));
                out.add(new Syllable(String.valueOf(c), i, i + 1));
                cho = 0;
                jung = 0;
                jong = 0;
                start = i + 1;
            }
        }
        if (cho != 0 || jung != 0) out.add(make(cho, jung, jong, start, jamos.size()));
        return out;
    }

    private static Syllable make(int cho, int jung, int jong, int start, int end) {
        String text;
        if (cho != 0 && jung != 0) {
            int ci = CHO.indexOf((char) cho), vi = JUNG.indexOf((char) jung), ti = jong == 0 ? 0 : JONG.indexOf((char) jong);
            text = String.valueOf((char) (0xAC00 + (ci * 21 + vi) * 28 + ti));
        } else if (cho != 0) {
            text = String.valueOf((char) cho);
        } else {
            text = String.valueOf((char) jung);
        }
        return new Syllable(text, start, end);
    }

    public static String text(List<Syllable> syllables) {
        StringBuilder sb = new StringBuilder();
        for (Syllable s : syllables) sb.append(s.text);
        return sb.toString();
    }
}
