package com.rohslaw.voicekeyboard;

import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

/** 키보드 계산기: + − × ÷ % 괄호와 소수를 계산한다. 계산할 수 없으면 null. */
final class Calc {

    private final String s;
    private int i;

    private Calc(String s) {
        this.s = s;
    }

    static String eval(String expr) {
        if (expr == null) return null;
        String e = expr.replace(",", "").replace(" ", "");
        if (e.isEmpty()) return null;
        try {
            Calc c = new Calc(e);
            BigDecimal v = c.sum();
            if (c.i != e.length()) return null;
            return format(v);
        } catch (ArithmeticException | NumberFormatException | IndexOutOfBoundsException ex) {
            return null;
        }
    }

    /** 결과를 보기 좋게: 소수 끝 0 빼기, 너무 길면 10자리에서 반올림. */
    static String format(BigDecimal v) {
        BigDecimal r = v.setScale(10, RoundingMode.HALF_UP).stripTrailingZeros();
        if (r.compareTo(BigDecimal.ZERO) == 0) return "0";
        return r.toPlainString();
    }

    private BigDecimal sum() {
        BigDecimal v = product();
        while (i < s.length()) {
            char c = s.charAt(i);
            if (c == '+') {
                i++;
                v = v.add(product());
            } else if (c == '-' || c == '−') {
                i++;
                v = v.subtract(product());
            } else {
                break;
            }
        }
        return v;
    }

    private BigDecimal product() {
        BigDecimal v = unary();
        while (i < s.length()) {
            char c = s.charAt(i);
            if (c == '*' || c == '×') {
                i++;
                v = v.multiply(unary());
            } else if (c == '/' || c == '÷') {
                i++;
                BigDecimal d = unary();
                v = v.divide(d, MathContext.DECIMAL64);
            } else {
                break;
            }
        }
        return v;
    }

    private BigDecimal unary() {
        char c = s.charAt(i);
        if (c == '-' || c == '−') {
            i++;
            return unary().negate();
        }
        if (c == '+') {
            i++;
            return unary();
        }
        BigDecimal v = atom();
        // 퍼센트: 50% → 0.5
        while (i < s.length() && s.charAt(i) == '%') {
            i++;
            v = v.divide(BigDecimal.valueOf(100), MathContext.DECIMAL64);
        }
        return v;
    }

    private BigDecimal atom() {
        if (s.charAt(i) == '(') {
            i++;
            BigDecimal v = sum();
            if (i < s.length() && s.charAt(i) == ')') i++;
            return v;
        }
        int start = i;
        while (i < s.length() && (Character.isDigit(s.charAt(i)) || s.charAt(i) == '.')) i++;
        if (start == i) throw new NumberFormatException();
        return new BigDecimal(s.substring(start, i));
    }
}
