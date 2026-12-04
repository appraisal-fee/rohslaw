package com.rohslaw.voicekeyboard;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.ComponentName;
import android.content.Context;
import android.content.DialogInterface;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.net.Uri;
import android.os.Bundle;
import android.provider.Settings;
import android.text.InputType;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.inputmethod.InputMethodInfo;
import android.view.inputmethod.InputMethodManager;
import android.widget.Button;
import android.widget.CompoundButton;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;

import java.util.ArrayList;
import java.util.List;

/** 설정 화면: 사용 준비, 옵션, 문구·사전 관리. */
public class MainActivity extends Activity {

    private static final int REQ_MIC = 1;

    private LinearLayout box;
    private Row rowEnable;
    private Row rowMic;
    private Row rowA11y;
    private Row rowSwitch;
    private Row rowPick;
    private Row rowEngine;
    private Row rowPhrases;
    private Row rowDict;

    /** 제목 + 상태 글 + 오른쪽 단추로 된 한 줄. 모든 줄이 같은 틀을 쓴다. */
    private static final class Row {
        TextView title;
        TextView state;
        Button button;
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setTitle("말로 쓰는 키보드 설정");

        ScrollView scroll = new ScrollView(this);
        box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(20), dp(4), dp(20), dp(28));
        scroll.addView(box, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        setContentView(scroll);

        section("쓰는 법");
        step("1. 카카오톡·문자에서 입력칸을 누르면, 쓰던 키보드(삼성 천지인 등) 위에 파란 마이크 버튼이 함께 나타납니다.");
        step("2. 마이크 버튼을 누르고 말합니다. 말한 글이 입력칸에 바로 들어갑니다.");
        step("3. 마이크 버튼을 다시 누르면 멈춥니다.");
        step("4. 마이크 버튼을 길게 누르면 자주 쓰는 문구가 나옵니다. 끌면 버튼을 옮길 수 있습니다.");

        section("사용 준비");
        rowMic = row("① 마이크 권한", "허용", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, REQ_MIC);
            }
        });
        rowA11y = row("② 떠 있는 마이크 켜기", "열기", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                startActivity(new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS));
            }
        });
        hint("'열기'를 누른 뒤 '설치된 앱' → '말로 쓰는 키보드 · 떠 있는 마이크'를 켭니다. "
                + "삼성이 '휴대전화를 제어할 수 있다'는 경고를 보여 주는데, 이 앱은 마이크 버튼을 띄우고 "
                + "입력칸에 글을 넣는 데에만 쓰며 인터넷 권한이 없어 어떤 내용도 밖으로 보내지 않습니다.");
        Row restricted = row("스위치가 눌리지 않을 때", "앱 정보", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                        Uri.fromParts("package", getPackageName(), null)));
            }
        });
        restricted.state.setText("앱 정보 오른쪽 위 ⋮ → '제한된 설정 허용'을 누른 뒤 ②를 다시 합니다");

        section("시험 입력");
        EditText test = new EditText(this);
        test.setHint("여기를 누르면 키보드 위에 마이크 버튼이 나타납니다");
        test.setMinLines(3);
        test.setGravity(Gravity.TOP | Gravity.START);
        test.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        box.addView(test, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));

        section("떠 있는 마이크");
        toggle("키보드 위에 마이크 버튼 보이기", Store.isOverlayOn(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setOverlayOn(MainActivity.this, checked);
            }
        });
        hint("잠시 안 보이게 하려면 끄면 됩니다. 비밀번호 칸에서는 나타나지 않습니다.");
        Row position = row("버튼 위치", "처음대로", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                Store.resetOverlayPosition(MainActivity.this);
                Toast.makeText(MainActivity.this, "버튼 위치를 처음대로 되돌렸습니다", Toast.LENGTH_SHORT).show();
            }
        });
        position.state.setText("키보드 오른쪽 위로 되돌립니다");

        section("받아쓰기 옵션");
        toggle("연속 받아쓰기", Store.isContinuous(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setContinuous(MainActivity.this, checked);
            }
        });
        hint("켜면 말을 잠시 멈춰도 꺼지지 않고, 직접 끄거나 1분 동안 말이 없을 때까지 계속 받아 적습니다.");
        toggle("말로 문장부호·줄바꿈", Store.isPunct(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setPunct(MainActivity.this, checked);
            }
        });
        hint("'마침표', '쉼표', '물음표', '느낌표'라고 말하면 기호로, '줄바꿈'은 다음 줄로, "
                + "'문단바꿈'은 한 줄 띄우고 다음 줄로 바뀝니다. '마침표를'처럼 조사가 붙으면 글자 그대로 적습니다.");
        rowEngine = row("음성 인식 엔진", "변경", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                chooseEngine();
            }
        });
        hint("인식이 잘 안 되면 다른 엔진으로 바꿔 보세요. 음성은 고른 엔진(구글·삼성 등)이 처리하며, "
                + "이 앱은 인터넷 권한이 없어 어떤 내용도 따로 보내지 않습니다.");

        section("문구와 사전");
        rowPhrases = row("자주 쓰는 문구", "관리", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                openList(Store.PHRASES);
            }
        });
        rowDict = row("용어 교정 사전", "관리", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                openList(Store.DICT);
            }
        });
        Row backup = row("백업", "복사", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                copyBackup();
            }
        });
        backup.state.setText("문구와 사전을 글자로 복사합니다");
        Row restore = row("복원", "붙여넣기", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                restoreBackup();
            }
        });
        restore.state.setText("복사해 둔 백업으로 되돌립니다");

        section("키보드로 바꿔 쓰기 (필요할 때만)");
        hint("떠 있는 마이크가 글자를 넣지 못하는 앱에서는, 이 앱을 키보드로 바꿔 쓸 수 있습니다.");
        rowEnable = row("키보드 사용 설정", "열기", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                startActivity(new Intent(Settings.ACTION_INPUT_METHOD_SETTINGS));
            }
        });
        rowSwitch = row("전환 버튼 켜기", "열기", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                startActivity(new Intent(Settings.ACTION_INPUT_METHOD_SETTINGS));
            }
        });
        rowSwitch.state.setText("'내비게이션 바에 입력 방식 버튼 표시'를 켭니다");
        rowPick = row("키보드 바꾸기", "선택", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                InputMethodManager imm = (InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE);
                if (imm != null) imm.showInputMethodPicker();
            }
        });
        toggle("말이 끝나면 쓰던 키보드로 돌아가기", Store.isAutoReturn(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setAutoReturn(MainActivity.this, checked);
            }
        });
        toggle("키보드가 뜨면 바로 듣기", Store.isAutoStart(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setAutoStart(MainActivity.this, checked);
            }
        });

        TextView footer = new TextView(this);
        footer.setGravity(Gravity.CENTER);
        footer.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        footer.setTextColor(getColor(R.color.app_sub));
        footer.setText("개발자 노상엽 · 버전 " + versionName());
        LinearLayout.LayoutParams flp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        flp.topMargin = dp(32);
        box.addView(footer, flp);
    }

    @Override
    protected void onResume() {
        super.onResume();
        refresh();
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) refresh();
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode != REQ_MIC) return;
        boolean granted = grantResults.length > 0 && grantResults[0] == PackageManager.PERMISSION_GRANTED;
        if (!granted && !shouldShowRequestPermissionRationale(Manifest.permission.RECORD_AUDIO)) {
            // 다시 묻지 않도록 거부된 경우: 앱 정보 화면에서 직접 허용하게 한다.
            Toast.makeText(this, "앱 정보의 '권한'에서 마이크를 허용해 주세요", Toast.LENGTH_LONG).show();
            Intent intent = new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                    Uri.fromParts("package", getPackageName(), null));
            startActivity(intent);
        }
        refresh();
    }

    // ───────────────────────── 상태 표시 ─────────────────────────

    private void refresh() {
        if (rowEnable == null) return;
        mark(rowA11y, isA11yOn(), "켜져 있음", "꺼져 있음");
        mark(rowEnable, isEnabled(), "사용 중", "꺼져 있음");
        mark(rowMic, hasMic(), "허용됨", "허용 필요");
        rowPick.state.setText(isSelected()
                ? "지금: 말로 쓰는 키보드"
                : "지금: 쓰던 키보드 (평소에는 이 상태가 맞습니다)");
        rowEngine.state.setText(engineLabel(Store.getEngine(this)));
        rowPhrases.state.setText(Store.getList(this, Store.PHRASES).size() + "개 등록됨");
        rowDict.state.setText(Store.getList(this, Store.DICT).size() + "개 등록됨");
    }

    private void mark(Row row, boolean ok, String yes, String no) {
        row.state.setText(ok ? yes : no);
        row.state.setTextColor(getColor(ok ? R.color.app_ok : R.color.app_warn));
    }

    private boolean isEnabled() {
        InputMethodManager imm = (InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE);
        if (imm == null) return false;
        for (InputMethodInfo info : imm.getEnabledInputMethodList()) {
            if (getPackageName().equals(info.getPackageName())) return true;
        }
        return false;
    }

    private boolean isA11yOn() {
        String list = Settings.Secure.getString(getContentResolver(), Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES);
        if (list == null) return false;
        String me = new ComponentName(this, MicOverlayService.class).flattenToString();
        String shortMe = new ComponentName(this, MicOverlayService.class).flattenToShortString();
        for (String item : list.split(":")) {
            if (item.equalsIgnoreCase(me) || item.equalsIgnoreCase(shortMe)) return true;
        }
        return false;
    }

    private boolean hasMic() {
        return checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED;
    }

    private boolean isSelected() {
        String current = Settings.Secure.getString(getContentResolver(), Settings.Secure.DEFAULT_INPUT_METHOD);
        return current != null && current.startsWith(getPackageName() + "/");
    }

    private String versionName() {
        try {
            PackageInfo info = getPackageManager().getPackageInfo(getPackageName(), 0);
            return info.versionName;
        } catch (PackageManager.NameNotFoundException e) {
            return "";
        }
    }

    // ───────────────────────── 인식 엔진 ─────────────────────────

    private List<ResolveInfo> engines() {
        return getPackageManager().queryIntentServices(new Intent("android.speech.RecognitionService"), 0);
    }

    private String engineLabel(String flat) {
        if (flat == null || flat.isEmpty()) return "휴대폰 기본 엔진";
        for (ResolveInfo info : engines()) {
            ComponentName cn = new ComponentName(info.serviceInfo.packageName, info.serviceInfo.name);
            if (cn.flattenToString().equals(flat)) return String.valueOf(info.loadLabel(getPackageManager()));
        }
        return "휴대폰 기본 엔진";
    }

    private void chooseEngine() {
        final List<String> values = new ArrayList<>();
        List<String> labels = new ArrayList<>();
        values.add("");
        labels.add("휴대폰 기본 엔진");
        for (ResolveInfo info : engines()) {
            ComponentName cn = new ComponentName(info.serviceInfo.packageName, info.serviceInfo.name);
            values.add(cn.flattenToString());
            labels.add(String.valueOf(info.loadLabel(getPackageManager())));
        }
        int checked = Math.max(0, values.indexOf(Store.getEngine(this)));
        new AlertDialog.Builder(this)
                .setTitle("음성 인식 엔진")
                .setSingleChoiceItems(labels.toArray(new String[0]), checked, new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface dialog, int which) {
                        Store.setEngine(MainActivity.this, values.get(which));
                        dialog.dismiss();
                        refresh();
                    }
                })
                .setNegativeButton("취소", null)
                .show();
    }

    // ───────────────────────── 문구·사전 ─────────────────────────

    private void openList(int kind) {
        Intent intent = new Intent(this, ListEditActivity.class);
        intent.putExtra(ListEditActivity.EXTRA_KIND, kind);
        startActivity(intent);
    }

    private void copyBackup() {
        ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
        if (cm == null) return;
        cm.setPrimaryClip(ClipData.newPlainText("말로 쓰는 키보드 백업", Store.exportAll(this)));
        Toast.makeText(this, "복사했습니다. 메모 앱 등에 붙여넣어 보관하세요", Toast.LENGTH_LONG).show();
    }

    private void restoreBackup() {
        final EditText input = new EditText(this);
        input.setHint("복사해 둔 백업 내용을 여기에 붙여넣으세요");
        input.setMinLines(4);
        input.setGravity(Gravity.TOP | Gravity.START);
        LinearLayout wrap = new LinearLayout(this);
        wrap.setPadding(dp(20), dp(8), dp(20), 0);
        wrap.addView(input, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));
        new AlertDialog.Builder(this)
                .setTitle("백업으로 되돌리기")
                .setMessage("지금 등록된 문구와 사전은 백업 내용으로 바뀝니다.")
                .setView(wrap)
                .setPositiveButton("되돌리기", new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface dialog, int which) {
                        boolean ok = Store.importAll(MainActivity.this, input.getText().toString());
                        Toast.makeText(MainActivity.this,
                                ok ? "되돌렸습니다" : "백업 내용이 올바르지 않습니다", Toast.LENGTH_LONG).show();
                        refresh();
                    }
                })
                .setNegativeButton("취소", null)
                .show();
    }

    // ───────────────────────── 화면 구성 도우미 ─────────────────────────

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    private void section(String title) {
        TextView view = new TextView(this);
        view.setText(title);
        view.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        view.setTextColor(getColor(R.color.app_accent));
        view.setTypeface(view.getTypeface(), android.graphics.Typeface.BOLD);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.topMargin = dp(24);
        lp.bottomMargin = dp(4);
        box.addView(view, lp);

        View line = new View(this);
        line.setBackgroundColor(getColor(R.color.app_line));
        box.addView(line, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(1)));
    }

    private void step(String text) {
        TextView view = new TextView(this);
        view.setText(text);
        view.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        view.setTextColor(0xFF1B1F26);
        view.setLineSpacing(dp(3), 1f);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.topMargin = dp(10);
        box.addView(view, lp);
    }

    private void hint(String text) {
        TextView view = new TextView(this);
        view.setText(text);
        view.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        view.setTextColor(getColor(R.color.app_sub));
        view.setLineSpacing(dp(3), 1f);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.bottomMargin = dp(6);
        box.addView(view, lp);
    }

    private Row row(String title, String buttonText, View.OnClickListener listener) {
        Row row = new Row();

        LinearLayout line = new LinearLayout(this);
        line.setOrientation(LinearLayout.HORIZONTAL);
        line.setGravity(Gravity.CENTER_VERTICAL);
        line.setMinimumHeight(dp(64));

        LinearLayout texts = new LinearLayout(this);
        texts.setOrientation(LinearLayout.VERTICAL);

        row.title = new TextView(this);
        row.title.setText(title);
        row.title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
        row.title.setTextColor(0xFF1B1F26);
        texts.addView(row.title);

        row.state = new TextView(this);
        row.state.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        row.state.setTextColor(getColor(R.color.app_sub));
        texts.addView(row.state);

        line.addView(texts, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));

        row.button = new Button(this);
        row.button.setText(buttonText);
        row.button.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        row.button.setAllCaps(false);
        row.button.setOnClickListener(listener);
        line.addView(row.button, new LinearLayout.LayoutParams(dp(104), dp(48)));

        box.addView(line, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));
        return row;
    }

    private void toggle(String title, boolean checked, CompoundButton.OnCheckedChangeListener listener) {
        Switch sw = new Switch(this);
        sw.setText(title);
        sw.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
        sw.setTextColor(0xFF1B1F26);
        sw.setChecked(checked);
        sw.setMinHeight(dp(56));
        sw.setOnCheckedChangeListener(listener);
        box.addView(sw, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));
    }
}
