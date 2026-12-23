package com.rohslaw.voicekeyboard;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.provider.MediaStore;
import android.text.InputType;
import android.util.TypedValue;
import android.view.Gravity;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import com.google.mlkit.vision.common.InputImage;
import com.google.mlkit.vision.text.Text;
import com.google.mlkit.vision.text.TextRecognition;
import com.google.mlkit.vision.text.TextRecognizer;
import com.google.mlkit.vision.text.korean.KoreanTextRecognizerOptions;

import java.io.IOException;

/**
 * 📷 찍어서 넣기: 카메라로 찍거나 사진을 고르면 글자를 읽어(휴대폰 안에서, 인터넷 없이) 보여 주고,
 * 고친 뒤 '넣기'를 누르면 키보드가 원래 글 칸에 넣는다.
 */
public class CaptureActivity extends Activity {
    private static final int REQ_CAMERA = 1;
    private static final int REQ_PICK = 2;

    /** 키보드가 다음에 글 칸으로 돌아갈 때 넣을 글. */
    static String pending;
    static long pendingAt;

    private TextView status;
    private EditText result;
    private CheckBox join;
    private String raw = "";
    private TextRecognizer recognizer;

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        setTitle("찍어서 넣기");
        int pad = dp(16);
        ScrollView scroll = new ScrollView(this);
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(pad, pad, pad, pad);
        scroll.addView(box);

        LinearLayout top = new LinearLayout(this);
        top.setOrientation(LinearLayout.HORIZONTAL);
        Button shoot = button("📷 찍기");
        shoot.setOnClickListener(v -> openCamera());
        Button pick = button("🖼 사진 고르기");
        pick.setOnClickListener(v -> openPicker());
        top.addView(shoot, weight());
        top.addView(pick, weight());
        box.addView(top);

        status = new TextView(this);
        status.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        status.setPadding(0, dp(12), 0, dp(8));
        status.setText("서류·메모·화면을 찍으면 글자를 읽어 옵니다. 사진은 휴대폰 밖으로 나가지 않고, 읽은 뒤 지웁니다.");
        box.addView(status);

        join = new CheckBox(this);
        join.setText("줄바꿈을 합쳐 문장으로 잇기");
        join.setChecked(Store.flagOn(this, "ocr_join", true));
        join.setOnCheckedChangeListener((b, c) -> {
            Store.setFlagOn(this, "ocr_join", c);
            if (!raw.isEmpty()) result.setText(shape(raw));
        });
        box.addView(join);

        result = new EditText(this);
        result.setHint("읽은 글이 여기에 나옵니다. 넣기 전에 고칠 수 있습니다.");
        result.setMinLines(8);
        result.setGravity(Gravity.TOP | Gravity.START);
        result.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        box.addView(result, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT));

        LinearLayout bottom = new LinearLayout(this);
        bottom.setOrientation(LinearLayout.HORIZONTAL);
        bottom.setPadding(0, dp(12), 0, 0);
        Button cancel = button("취소");
        cancel.setOnClickListener(v -> finish());
        Button copy = button("복사");
        copy.setOnClickListener(v -> {
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) cm.setPrimaryClip(ClipData.newPlainText("찍어서 넣기", result.getText()));
            Toast.makeText(this, "복사했습니다", Toast.LENGTH_SHORT).show();
        });
        Button insert = button("넣기");
        insert.setOnClickListener(v -> {
            String t = result.getText().toString();
            if (t.trim().isEmpty()) {
                Toast.makeText(this, "넣을 글이 없습니다", Toast.LENGTH_SHORT).show();
                return;
            }
            pending = t;
            pendingAt = System.currentTimeMillis();
            finish();
        });
        bottom.addView(cancel, weight());
        bottom.addView(copy, weight());
        bottom.addView(insert, weight());
        box.addView(bottom);

        setContentView(scroll);
        recognizer = TextRecognition.getClient(new KoreanTextRecognizerOptions.Builder().build());
        if (saved == null) {
            if ("pick".equals(getIntent().getStringExtra("start"))) openPicker();
            else openCamera();
        }
    }

    @Override
    protected void onDestroy() {
        if (recognizer != null) recognizer.close();
        //noinspection ResultOfMethodCallIgnored
        PhotoProvider.file(this).delete();
        super.onDestroy();
    }

    private void openCamera() {
        Intent i = new Intent(MediaStore.ACTION_IMAGE_CAPTURE);
        Uri out = PhotoProvider.uri();
        i.putExtra(MediaStore.EXTRA_OUTPUT, out);
        i.setClipData(ClipData.newRawUri("", out));
        i.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
        try {
            startActivityForResult(i, REQ_CAMERA);
        } catch (ActivityNotFoundException | SecurityException e) {
            status.setText("카메라 앱을 열 수 없습니다. '사진 고르기'를 쓰세요.");
        }
    }

    private void openPicker() {
        Intent i = new Intent(Intent.ACTION_GET_CONTENT);
        i.setType("image/*");
        i.addCategory(Intent.CATEGORY_OPENABLE);
        try {
            startActivityForResult(Intent.createChooser(i, "사진 고르기"), REQ_PICK);
        } catch (ActivityNotFoundException e) {
            status.setText("사진을 고를 앱이 없습니다.");
        }
    }

    @Override
    protected void onActivityResult(int req, int res, Intent data) {
        super.onActivityResult(req, res, data);
        if (res != RESULT_OK) return;
        Uri uri = req == REQ_CAMERA ? PhotoProvider.uri() : data == null ? null : data.getData();
        if (uri == null) return;
        status.setText("글자를 읽는 중…");
        InputImage image;
        try {
            image = InputImage.fromFilePath(this, uri);
        } catch (IOException | RuntimeException e) {
            status.setText("사진을 열 수 없습니다.");
            return;
        }
        recognizer.process(image)
                .addOnSuccessListener(this::onText)
                .addOnFailureListener(e -> status.setText("글자를 읽지 못했습니다: " + e.getMessage()));
    }

    private void onText(Text text) {
        StringBuilder sb = new StringBuilder();
        for (Text.TextBlock b : text.getTextBlocks()) {
            if (sb.length() > 0) sb.append("\n\n");
            sb.append(b.getText());
        }
        raw = sb.toString().trim();
        if (raw.isEmpty()) {
            status.setText("글자를 찾지 못했습니다. 밝은 곳에서 글자가 화면에 크게 들어오게 다시 찍어 보세요.");
            return;
        }
        String cur = result.getText().toString().trim();
        String add = shape(raw);
        result.setText(cur.isEmpty() ? add : cur + "\n" + add);   // 여러 장을 이어서 읽을 수 있다
        result.setSelection(result.getText().length());
        status.setText("읽었습니다. 틀린 곳을 고친 뒤 '넣기'를 누르세요. 더 찍으면 아래에 이어 붙습니다.");
        //noinspection ResultOfMethodCallIgnored
        PhotoProvider.file(this).delete();
    }

    /** 줄 끝에서 끊긴 문장을 잇는다. 빈 줄(문단)은 남긴다. */
    private String shape(String s) {
        if (!join.isChecked()) return s;
        StringBuilder out = new StringBuilder();
        for (String para : s.split("\n\\s*\n")) {
            if (out.length() > 0) out.append("\n");
            StringBuilder p = new StringBuilder();
            for (String line : para.split("\n")) {
                line = line.trim();
                if (line.isEmpty()) continue;
                if (p.length() > 0) {
                    char last = p.charAt(p.length() - 1);
                    if (last != '-') p.append(' ');
                    else p.setLength(p.length() - 1);
                }
                p.append(line);
            }
            out.append(p);
        }
        return out.toString();
    }

    private Button button(String text) {
        Button b = new Button(this);
        b.setText(text);
        b.setAllCaps(false);
        b.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        return b;
    }

    private LinearLayout.LayoutParams weight() {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, dp(52), 1f);
        lp.setMargins(dp(4), 0, dp(4), 0);
        return lp;
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }
}
