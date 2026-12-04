package com.rohslaw.voicekeyboard;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.util.SparseArray;
import android.util.TypedValue;
import android.view.MotionEvent;
import android.view.View;

import java.util.ArrayList;
import java.util.List;

/**
 * 자판 전체를 한 화면에 직접 그린다. 키마다 화면 부품을 따로 만들지 않아 가볍고,
 * 여러 손가락을 동시에 받아 빠르게 칠 때도 놓치지 않는다. 키 사이 빈틈 없이 가장 가까운 키로 받는다.
 */
public class KeyboardView extends View {

    /** 키 하나. */
    public static final class Key {
        public String label;
        public final String action;
        final float weight;
        final boolean func;
        final boolean spacer;
        public boolean accent;
        public float textSp;
        final RectF rect = new RectF();
        boolean pressed;

        Key(String label, String action, float weight, boolean func, boolean spacer) {
            this.label = label;
            this.action = action;
            this.weight = weight;
            this.func = func;
            this.spacer = spacer;
        }
    }

    /** 자판 한 줄. */
    public static final class Row {
        final List<Key> keys = new ArrayList<>();

        public Key add(String label, String action, float weight, boolean func) {
            Key k = new Key(label, action, weight, func, false);
            keys.add(k);
            return k;
        }

        public void space(float weight) {
            keys.add(new Key("", "", weight, false, true));
        }
    }

    /** 키 눌림을 받는 쪽. */
    public interface Listener {
        void onPress(Key key);

        void onDrag(Key key, float dx);

        void onRelease(Key key, float dx, boolean cancelled);
    }

    private final List<Row> rows = new ArrayList<>();
    private final SparseArray<Key> down = new SparseArray<>();
    private final SparseArray<float[]> downAt = new SparseArray<>();
    private final Paint fill = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint text = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final float inset;
    private final float radius;
    private final int cKey, cFunc, cPressed, cText, cSub, cAccent;
    private Listener listener;

    public KeyboardView(Context context) {
        super(context);
        inset = dp(3);
        radius = dp(7);
        cKey = context.getColor(R.color.kb_key);
        cFunc = context.getColor(R.color.kb_key_func);
        cPressed = context.getColor(R.color.kb_key_pressed);
        cText = context.getColor(R.color.kb_text);
        cSub = context.getColor(R.color.kb_text_sub);
        cAccent = context.getColor(R.color.kb_accent);
        text.setTextAlign(Paint.Align.CENTER);
        text.setTypeface(Typeface.create(Typeface.DEFAULT, Typeface.NORMAL));
        setHapticFeedbackEnabled(true);
    }

    public void setListener(Listener listener) {
        this.listener = listener;
    }

    public Row newRow() {
        Row r = new Row();
        rows.add(r);
        return r;
    }

    /** 새 자판을 그리기 전에 비운다. 누르고 있던 키는 그대로 놓아준다. */
    public void clearRows() {
        rows.clear();
        down.clear();
        downAt.clear();
    }

    public void refresh() {
        layoutKeys(getWidth(), getHeight());
        invalidate();
    }

    @Override
    protected void onSizeChanged(int w, int h, int oldw, int oldh) {
        super.onSizeChanged(w, h, oldw, oldh);
        layoutKeys(w, h);
    }

    private void layoutKeys(int w, int h) {
        if (rows.isEmpty() || w == 0 || h == 0) return;
        float rowH = (float) h / rows.size();
        for (int i = 0; i < rows.size(); i++) {
            Row r = rows.get(i);
            float total = 0;
            for (Key k : r.keys) total += k.weight;
            float x = 0;
            for (Key k : r.keys) {
                float kw = w * k.weight / total;
                k.rect.set(x, i * rowH, x + kw, (i + 1) * rowH);
                x += kw;
            }
        }
    }

    @Override
    protected void onDraw(Canvas canvas) {
        for (Row r : rows) {
            for (Key k : r.keys) {
                if (k.spacer) continue;
                fill.setColor(k.pressed ? cPressed : (k.func ? cFunc : cKey));
                canvas.drawRoundRect(k.rect.left + inset, k.rect.top + inset,
                        k.rect.right - inset, k.rect.bottom - inset, radius, radius, fill);
                drawLabel(canvas, k);
            }
        }
    }

    private void drawLabel(Canvas canvas, Key k) {
        float sp = k.textSp > 0 ? k.textSp : (k.func ? 15 : (k.label.length() > 1 ? 19 : 22));
        text.setTextSize(TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, sp, getResources().getDisplayMetrics()));
        text.setColor(k.accent ? cAccent : ("space".equals(k.action) ? cSub : cText));
        String[] lines = k.label.split("\n");
        float lineH = text.getFontSpacing();
        float cy = k.rect.centerY() - (lines.length - 1) * lineH / 2f;
        float maxW = k.rect.width() - inset * 4;
        for (int i = 0; i < lines.length; i++) {
            String line = lines[i];
            float tw = text.measureText(line);
            if (tw > maxW && tw > 0) {
                float keep = text.getTextSize();
                text.setTextSize(keep * maxW / tw);
                canvas.drawText(line, k.rect.centerX(), cy + i * lineH - (text.ascent() + text.descent()) / 2f, text);
                text.setTextSize(keep);
            } else {
                canvas.drawText(line, k.rect.centerX(), cy + i * lineH - (text.ascent() + text.descent()) / 2f, text);
            }
        }
    }

    /** 닿은 자리에서 가장 가까운 키를 찾는다 (키 사이 틈에 닿아도 놓치지 않게). */
    private Key keyAt(float x, float y) {
        if (rows.isEmpty()) return null;
        Row row = null;
        for (Row r : rows) {
            if (r.keys.isEmpty()) continue;
            RectF any = r.keys.get(0).rect;
            if (y >= any.top && y < any.bottom) row = r;
        }
        if (row == null) row = y < 0 ? rows.get(0) : rows.get(rows.size() - 1);
        Key best = null;
        float bestDist = Float.MAX_VALUE;
        for (Key k : row.keys) {
            if (k.spacer) continue;
            if (x >= k.rect.left && x < k.rect.right) return k;
            float d = Math.min(Math.abs(x - k.rect.left), Math.abs(x - k.rect.right));
            if (d < bestDist) {
                bestDist = d;
                best = k;
            }
        }
        return best;
    }

    @Override
    public boolean onTouchEvent(MotionEvent e) {
        int action = e.getActionMasked();
        switch (action) {
            case MotionEvent.ACTION_DOWN:
            case MotionEvent.ACTION_POINTER_DOWN: {
                int idx = e.getActionIndex();
                int id = e.getPointerId(idx);
                Key k = keyAt(e.getX(idx), e.getY(idx));
                if (k == null) return true;
                // 앞서 누르던 손가락이 있으면(빠르게 이어 칠 때) 그 키를 먼저 끝낸다.
                if (action == MotionEvent.ACTION_POINTER_DOWN) releaseAllExcept(id, e);
                down.put(id, k);
                downAt.put(id, new float[]{e.getX(idx), e.getY(idx)});
                k.pressed = true;
                invalidate();
                if (listener != null) listener.onPress(k);
                return true;
            }
            case MotionEvent.ACTION_MOVE: {
                for (int i = 0; i < e.getPointerCount(); i++) {
                    int id = e.getPointerId(i);
                    Key k = down.get(id);
                    float[] at = downAt.get(id);
                    if (k != null && at != null && listener != null) listener.onDrag(k, e.getX(i) - at[0]);
                }
                return true;
            }
            case MotionEvent.ACTION_UP:
            case MotionEvent.ACTION_POINTER_UP: {
                int idx = e.getActionIndex();
                release(e.getPointerId(idx), e.getX(idx), false);
                return true;
            }
            case MotionEvent.ACTION_CANCEL: {
                for (int i = 0; i < e.getPointerCount(); i++) release(e.getPointerId(i), e.getX(i), true);
                return true;
            }
            default:
                return true;
        }
    }

    private void releaseAllExcept(int keepId, MotionEvent e) {
        for (int i = 0; i < e.getPointerCount(); i++) {
            int id = e.getPointerId(i);
            if (id != keepId && down.get(id) != null) release(id, e.getX(i), false);
        }
    }

    private void release(int id, float x, boolean cancelled) {
        Key k = down.get(id);
        float[] at = downAt.get(id);
        down.remove(id);
        downAt.remove(id);
        if (k == null) return;
        k.pressed = false;
        invalidate();
        if (listener != null) listener.onRelease(k, at == null ? 0 : x - at[0], cancelled);
    }

    private float dp(float v) {
        return v * getResources().getDisplayMetrics().density;
    }
}
