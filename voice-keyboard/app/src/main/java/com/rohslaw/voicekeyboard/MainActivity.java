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
    private Row rowLayout;
    private Row rowTop;
    private Row rowSilence;
    private Row rowHeight;
    private Row rowTheme;
    private Row rowWords;
    private Row rowShortcuts;
    private Row rowLatency;
    private Row rowAiKey;
    private Row rowKiwi;
    private Switch kiwiToggle;
    private static final String KIWI_URL =
            "https://github.com/bab2min/Kiwi/releases/download/v0.25.0/kiwi_model_v0.25.0_base.tgz";
    private Row rowAiModel;
    private Row rowAiAuto;
    private static final String[] AI_AUTO = {"끔", "문장 다듬기", "영어로 번역", "일본어로 번역"};
    private static final String[] AI_MODELS = {"빠르게 (Claude Haiku)", "정확하게 (Claude Sonnet)"};
    private Row rowKeyText;
    private static final int REQ_SAVE = 41, REQ_OPEN = 42;
    private static final String[] KEY_TEXT_LABELS = {"작게", "보통 (기본)", "크게", "아주 크게"};
    private Row rowHaptic;
    private Row rowMicPos;
    private Row rowPick;
    private Row rowEngine;
    private Row rowPhrases;
    private Row rowDict;
    private Row rowUpdate;
    private static final int REQ_NOTI = 2;
    private boolean updateBusy;
    private int pendingInstall;      // '출처를 알 수 없는 앱' 허용하러 간 사이 기다리는 새 버전 번호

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
        step("1. 아래 '사용 준비'에서 이 키보드를 켜고 기본 키보드로 정합니다. 천지인·쿼티 자판이 들어 있어 이것 하나로 씁니다.");
        step("2. 스페이스바를 오른쪽에서 왼쪽으로 밀면 말하기가 시작됩니다. 다시 밀거나 위 줄 마이크를 누르면 멈춥니다.");
        step("3. 스페이스바를 왼쪽에서 오른쪽으로 밀면 한글과 영어가 바뀝니다.");
        step("4. ☰를 누르면 이모티콘·클립보드·편집·계산기·오늘 날짜·한 손·설정이 나옵니다. 숫자 줄을 켜면 ☰는 숫자 0 옆에 있습니다.");
        step("5. 쿼티 글자 키를 길게 누르면 구석의 숫자·기호가 들어갑니다. ☰를 길게 누르면 다른 키보드로 바꿉니다.");
        step("6. 스페이스바를 길게 누른 채 좌우로 끌면 커서가 움직입니다. ⌫를 왼쪽으로 밀면 낱말 단위로 지웁니다(멀리 밀수록 여러 낱말).");
        step("7. 'ㅇㄴㅎ'처럼 단축어를 치고 띄우면 '안녕하세요.'로 펼쳐집니다. 20240814처럼 8자리를 치고 띄우면 2024. 8. 14.로 바뀝니다.");

        section("사용 준비");
        rowEnable = row("① 키보드 사용 설정", "열기", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                startActivity(new Intent(Settings.ACTION_INPUT_METHOD_SETTINGS));
            }
        });
        rowPick = row("② 기본 키보드로 정하기", "선택", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                InputMethodManager imm = (InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE);
                if (imm != null) imm.showInputMethodPicker();
            }
        });
        rowMic = row("③ 마이크 권한", "허용", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, REQ_MIC);
            }
        });
        hint("①에서 '말로 쓰는 키보드'를 켜고, ②에서 이 키보드를 고르면 어느 앱에서나 이 키보드가 뜹니다. "
                + "삼성 키보드로 돌아가려면 키보드의 ☰를 길게 누르세요.");

        section("PC에 말하기");
        row("휴대폰 음성 인식으로 PC에 입력", "열기", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                startActivity(new Intent(MainActivity.this, PcLinkActivity.class));
            }
        }).state.setText("블루투스로 '말로 쓰는 키보드 PC'에 보냅니다");
        hint("PC 프로그램 알림 영역 메뉴에서 '휴대폰에서 받기'를 켜고, 휴대폰과 PC를 블루투스로 한 번 짝 맺어 두면 됩니다. "
                + "인터넷·와이파이 없이 휴대폰의 음성 인식(삼성·구글)을 그대로 씁니다.");

        section("새 버전");
        rowUpdate = row("새 버전 확인", "확인", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                if (Updater.newer(MainActivity.this)) startUpdate(Updater.known(MainActivity.this));
                else checkUpdate(true);
            }
        });
        toggle("새 버전이 나오면 알림", Updater.enabled(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setFlagOn(MainActivity.this, "update_check", checked);
                if (checked) askNotifyPermission();
            }
        });
        hint("하루에 한 번 새 버전이 있는지 확인해 휴대폰 알림으로 알려 줍니다. 알림이나 위 '설치'를 누르면 받아서 바로 설치 화면이 뜨고, "
                + "'업데이트'를 누르면 덮어써집니다. 설정·사전·문구·단축어는 그대로 남습니다. 공용 기기 모드에서는 알리지 않습니다.");

        section("병원 태블릿 · 동의서·설문");
        toggle("공용 기기 모드", Store.flagOn(this, "shared_device", false), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setFlagOn(MainActivity.this, "shared_device", checked);
            }
        });
        hint("여러 사람이 같은 태블릿을 쓸 때 켭니다. 입력한 낱말을 배우지 않고 추천 낱말을 보이지 않으며, "
                + "AI 기능과 키보드의 ⚙ 설정 단추를 숨기고, 글 칸을 벗어나면 키보드에 남은 글을 지웁니다. "
                + "앞사람의 답이나 개인정보가 다음 사람에게 보이지 않게 합니다. "
                + "또 칸 이름을 보고 알맞게 돕습니다: 생년월일·연락처 칸은 숫자 자판부터, 관계 칸은 '본인·배우자·자녀·부모…' 단추, "
                + "날짜 칸은 '오늘 날짜' 단추, 의견·건의·기타 칸은 아래 '빠른 답' 단추가 위 줄에 나옵니다.");
        row("동의서·설문 빠른 답", "관리", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                openList(Store.SURVEY);
            }
        });
        toggle("큰 글씨·큰 단추", Store.flagOn(this, "big_mode", false), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setFlagOn(MainActivity.this, "big_mode", checked);
            }
        });
        hint("자판 키와 글자, 마이크를 크게 합니다. 어르신이 쓰기 편합니다.");
        toggle("쉬운 안내 (글자)", Store.flagOn(this, "easy_guide", false), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setFlagOn(MainActivity.this, "easy_guide", checked);
            }
        });
        hint("마이크를 누르면 '🎤 말씀하세요', 다 말하면 '✅ 입력되었습니다'를 크게 보여 줍니다. 한 번에 한 답씩 받습니다.");
        toggle("쉬운 안내 (소리)", Store.flagOn(this, "easy_voice", false), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setFlagOn(MainActivity.this, "easy_voice", checked);
            }
        });
        hint("'말씀하세요', '입력되었습니다'를 소리로도 알려 줍니다 (휴대폰의 글 읽어 주기 엔진 사용). "
                + "안내가 끝난 뒤에 듣기 시작해 안내 소리가 글로 들어가지 않습니다. '쉬운 안내 (글자)'와 함께 켜세요.");

        section("삼성 키보드와 함께 쓰기");
        toggle("마이크만 보이기", Store.flagOn(this, "mic_only", false), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setFlagOn(MainActivity.this, "mic_only", checked);
            }
        });
        toggle("작은 마이크 바 (한 줄 높이)", Store.flagOn(this, "mic_compact", false), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setFlagOn(MainActivity.this, "mic_compact", checked);
            }
        });
        toggle("말이 끝나면 이전 키보드로 돌아가기", Store.flagOn(this, "mic_only_return", true),
                new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setFlagOn(MainActivity.this, "mic_only_return", checked);
            }
        });
        hint("글자는 삼성 키보드로 치고, 말할 때만 이 키보드로 넘어오는 방식입니다. "
                + "① 삼성 키보드를 기본 키보드로 두고 ② 휴대폰 설정에서 '내비게이션 바에 키보드 버튼 표시'를 켭니다. "
                + "③ 말하고 싶을 때 화면 맨 아래 오른쪽의 키보드 단추로 '말로 쓰는 키보드'를 고르면 "
                + "자판 없이 큰 마이크가 뜨고 바로 듣기 시작하며, 말이 끝나면 삼성 키보드로 저절로 돌아갑니다. "
                + "마이크 화면의 ⌨ 자판을 누르면 이번에는 천지인·쿼티 자판으로 계속 쓸 수 있습니다.");
        hint("이 키보드는 안드로이드 표준 '음성 입력'으로도 등록되어 있어, 표준 방식을 따르는 키보드(일부 구형 휴대폰 키보드 등)에서는 "
                + "그 키보드의 마이크 단추로 바로 이 마이크 화면이 뜰 수 있습니다. 최신 삼성 키보드의 마이크 단추는 "
                + "삼성·구글 음성 입력만 부르므로 위 ③의 방법을 쓰세요.");

        section("시험 입력");
        EditText test = new EditText(this);
        test.setHint("여기를 눌러 자판과 말하기를 시험해 보세요");
        test.setMinLines(3);
        test.setGravity(Gravity.TOP | Gravity.START);
        test.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        box.addView(test, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));

        section("자판");
        rowLayout = row("한글 자판", "변경", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                chooseLayout();
            }
        });
        rowTop = row("키보드 위 줄", "변경", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                chooseTopRow();
            }
        });
        toggle("키보드 위 줄 늘 보이기", !Store.isStripHidden(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setStripHidden(MainActivity.this, !checked);
            }
        });
        hint("끄면(기본) 키보드 위 줄은 숨어 있다가 말할 때와 ☰를 누를 때만 나옵니다. "
                + "이때 마이크는 숫자키(!#1) 옆에, ☰는 숫자 줄 끝이나 숫자키 옆에 있고, 인사말은 ☰ → 💬 문구에서 넣습니다. "
                + "추천 단어는 위 줄을 늘 보이게 했을 때만 나옵니다."); 
        toggle("천지인: 띄어쓰기 한 번에 바로 띄우기", Store.isSpaceOnce(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setSpaceOnce(MainActivity.this, checked);
            }
        });
        hint("끄면 삼성 천지인처럼 글자 뒤 첫 띄어쓰기는 글자 확정, 두 번째가 띄어쓰기입니다. "
                + "같은 자음을 이어 쓸 때(예: ㅋㅋ)는 사이에 띄어쓰기를 한 번 누르면 됩니다.");
        toggle("내 손버릇에 맞추기", Store.flagOn(this, "touch_bias_on", true), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setFlagOn(MainActivity.this, "touch_bias_on", checked);
            }
        });
        hint("키마다 내가 늘 누르는 자리(가운데보다 조금 아래 등)를 배워, 옆 키를 누른 것으로 잘못 보는 일을 줄입니다. "
                + "키를 15번쯤 누른 뒤부터 적용되고, 누르자마자 ⌫로 지운 것은 배우지 않습니다.");
        row("손버릇 초기화", "초기화", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                Store.setFlagOn(MainActivity.this, "touch_bias_reset", true);
                Store.setText(MainActivity.this, "touch_bias", "");
                Toast.makeText(MainActivity.this, "손버릇 기록을 지웠습니다", Toast.LENGTH_SHORT).show();
            }
        }).state.setText("배운 누름 자리를 지우고 처음부터 다시 배웁니다");
        rowLatency = row("키보드 반응 시간", "새로 보기", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                refresh();
            }
        });
        hint("손가락이 키에 닿은 순간부터 키보드가 글자를 앱으로 보내기까지 걸린 시간입니다. "
                + "보통 1~3ms이며, 이 값이 작은데도 늦게 느껴지면 글을 받는 앱(카톡 등) 쪽에서 화면에 그리는 시간입니다.");
        rowHaptic = row("키 진동 세기", "변경", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                choose("키 진동 세기", HAPTIC_LABELS, Store.getHapticLevel(MainActivity.this), new Pick() {
                    @Override
                    public void picked(int which) {
                        Store.setHapticLevel(MainActivity.this, which);
                    }
                });
            }
        });
        toggle("자판에 마이크 버튼 보이기", Store.isMicShown(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setMicShown(MainActivity.this, checked);
                refresh();
            }
        });
        rowMicPos = row("마이크 버튼 자리", "변경", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                choose("마이크 버튼 자리", MIC_LABELS, Store.getMicPlace(MainActivity.this), new Pick() {
                    @Override
                    public void picked(int which) {
                        Store.setMicPlace(MainActivity.this, which);
                    }
                });
            }
        });
        hint("마이크 버튼을 꺼도 스페이스바를 오른쪽에서 왼쪽으로 밀면 말하기를 쓸 수 있습니다.");
        toggle("키를 누를 때 소리", Store.isSound(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setSound(MainActivity.this, checked);
            }
        });
        toggle("누른 글자 크게 보기 (미리보기)", Store.isPreview(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setPreview(MainActivity.this, checked);
            }
        });
        toggle("띄어쓰기 두 번으로 마침표", Store.isDoubleSpace(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setDoubleSpace(MainActivity.this, checked);
            }
        });
        toggle("영어 문장 첫 글자 대문자", Store.isAutoCap(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setAutoCap(MainActivity.this, checked);
            }
        });
        hint("쿼티 자판의 글자 키를 길게 누르면 오른쪽 위에 작게 적힌 숫자·기호가 들어갑니다. "
                + "천지인은 키를 길게 누르면 숫자가 들어갑니다.");

        section("보기");
        rowHeight = row("키보드 높이", "변경", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                choose("키보드 높이", new String[]{"낮게", "보통", "높게"}, Store.getHeight(MainActivity.this),
                        new Pick() {
                            @Override
                            public void picked(int which) {
                                Store.setHeight(MainActivity.this, which);
                            }
                        });
            }
        });
        rowTheme = row("테마", "변경", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                choose("테마", new String[]{"휴대폰 설정 따라", "밝게", "어둡게"}, Store.getTheme(MainActivity.this),
                        new Pick() {
                            @Override
                            public void picked(int which) {
                                Store.setTheme(MainActivity.this, which);
                            }
                        });
            }
        });
        rowKeyText = row("자판 글자 크기", "변경", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                choose("자판 글자 크기", KEY_TEXT_LABELS, Store.getKeyText(MainActivity.this), new Pick() {
                    @Override
                    public void picked(int which) {
                        Store.setKeyText(MainActivity.this, which);
                    }
                });
            }
        });
        Row oneHand = row("한 손 모드", "변경", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                choose("한 손 모드", new String[]{"끔", "왼손 (왼쪽으로)", "오른손 (오른쪽으로)"},
                        Store.getOneHand(MainActivity.this), new Pick() {
                            @Override
                            public void picked(int which) {
                                Store.setOneHand(MainActivity.this, which);
                            }
                        });
            }
        });
        oneHand.state.setText("키보드 ☰ → '한 손'으로도 켜고 끕니다");

        section("추천 단어와 클립보드");
        toggle("추천 단어", Store.isSuggest(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setSuggest(MainActivity.this, checked);
            }
        });
        hint("내가 친 단어를 이 휴대폰 안에만 기억해 두었다가, 치는 중에 위 줄에 추천합니다. "
                + "추천 단어를 길게 누르면 그 단어를 잊습니다. 비밀번호·주소 칸에서는 배우지 않습니다.");
        toggle("오타 자동 교정", Store.isAutoCorrect(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setAutoCorrect(MainActivity.this, checked);
            }
        });
        hint("띄어쓰기·문장부호를 누를 때 고칩니다. ① 자주 틀리는 맞춤법(됬→됐, 할께→할게, 몇일→며칠 등) "
                + "② 자주 쓰는 인사·업무 낱말과 한 글자만 다른 오타(안녀하세요→안녕하세요) "
                + "③ 내가 지우고 다시 고쳐 친 오타는 기억해 두었다가 다음부터 바로 고칩니다. "
                + "고쳐진 바로 뒤에 ⌫를 누르면 원래대로 돌아가고 그 낱말은 다시 고치지 않습니다.");
        toggle("고친 내용 스페이스바에 잠깐 보이기", Store.flagOn(this, "notice_fix", true),
                new CompoundButton.OnCheckedChangeListener() {
                    @Override
                    public void onCheckedChanged(CompoundButton b, boolean checked) {
                        Store.setFlagOn(MainActivity.this, "notice_fix", checked);
                    }
                });
        toggle("휴대폰 맞춤법 검사기도 쓰기", Store.flagOn(this, "system_spell", true),
                new CompoundButton.OnCheckedChangeListener() {
                    @Override
                    public void onCheckedChanged(CompoundButton b, boolean checked) {
                        Store.setFlagOn(MainActivity.this, "system_spell", checked);
                    }
                });
        hint("이 키보드로 못 고친 낱말을 휴대폰에 깔린 맞춤법 검사기(있을 때만)에 한 번 더 물어봅니다. 휴대폰 안에서만 처리됩니다.");
        toggle("보안 모드", Store.flagOn(this, "secure", false), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setFlagOn(MainActivity.this, "secure", checked);
            }
        });
        hint("켜면 낱말 배우기·클립보드 기록·문구 사용 기록을 멈춰, 환자 정보 같은 글이 휴대폰에 남지 않습니다. "
                + "교정은 그대로 됩니다. 키보드 ☰ → 🔒 보안 모드로도 켜고 끌 수 있고, 켜져 있으면 스페이스바에 🔒가 보입니다.");
        hint("☰ → ✓ 맞춤법 검사는 한 번에 고치고, ✓ 하나씩 검사는 고칠 곳마다 '바꾸기·건너뛰기'를 고릅니다.");
        Row habits = row("자주 내는 오타", "보기", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                showHabits();
            }
        });
        habits.state.setText("고친 기록과 자주 헷갈리는 자모 (쓸수록 그 실수를 더 잘 고칩니다)");
        hint("오타 교정은 한국어 낱말 약 2만 7천 개의 빈도 자료(wordfreq, Robyn Speer, CC BY-SA 4.0)와 "
                + "손가락이 닿은 위치, 앞 낱말과의 어울림, 내가 고쳐 친 기록을 함께 봅니다. 모두 휴대폰 안에서만 처리합니다.");
        toggle("용어 교정 사전을 타이핑에도 적용", Store.isDictTyping(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setDictTyping(MainActivity.this, checked);
            }
        });
        hint("'문구와 사전'에 등록한 말을 손으로 쳐도 띄어쓰기를 누를 때 바꿉니다. 이것도 바로 뒤 ⌫로 되돌립니다.");
        toggle("숫자 8자리를 날짜로 바꾸기", Store.isDate8(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setDate8(MainActivity.this, checked);
            }
        });
        hint("20240814처럼 올바른 날짜 8자리를 치고 띄우면 2024. 8. 14.로 바꿉니다. 바로 뒤 ⌫로 되돌립니다.");
        rowWords = row("배운 단어", "모두 지우기", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                new Words(MainActivity.this).clear();
                Toast.makeText(MainActivity.this, "배운 단어를 모두 지웠습니다. 키보드를 다시 열면 적용됩니다",
                        Toast.LENGTH_LONG).show();
                refresh();
            }
        });
        toggle("클립보드 기록", Store.isClipOn(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setClipOn(MainActivity.this, checked);
                if (!checked) Store.setStrings(MainActivity.this, "clips", new java.util.ArrayList<String>());
            }
        });
        hint("복사한 글을 최근 20개까지 이 휴대폰 안에만 모아 둡니다. 키보드 ☰ → '클립보드'에서 봅니다. "
                + "끄면 모아 둔 기록도 지웁니다.");

        section("받아쓰기 옵션");
        toggle("말로 고치기 명령", Store.flagOn(this, "voice_cmd", true), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setFlagOn(MainActivity.this, "voice_cmd", checked);
            }
        });
        hint("말하는 중에 \"방금 거 지워\", \"한 단어 지워\", \"회의를 미팅으로 바꿔 줘\"라고 하면 글을 고칩니다. "
                + "\"모두 지워\"(\"되돌려\"로 되살림), \"보내기\"(전송), \"그만\"(마이크 끄기)도 알아듣습니다.");
        toggle("연속 받아쓰기", Store.isContinuous(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setContinuous(MainActivity.this, checked);
            }
        });
        hint("켜면 말을 잠시 멈춰도 다음 말을 이어서 받아 적습니다. 꺼지는 때는 아래 '말이 멈추면 마이크 끄기'에서 정합니다.");
        rowSilence = row("말이 멈추면 마이크 끄기", "변경", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                chooseSilence();
            }
        });
        toggle("말로 문장부호·줄바꿈", Store.isPunct(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setPunct(MainActivity.this, checked);
            }
        });
        hint("'마침표', '쉼표', '물음표', '느낌표'라고 말하면 기호로, '줄바꿈'은 다음 줄로, "
                + "'문단바꿈'·'새 문단'은 한 줄 띄우고 다음 줄로 바뀝니다. '괄호 열고·닫고', '따옴표 열고·닫고', "
                + "'물결표', '가운뎃점', '쌍점', '빗금', '웃는 얼굴 이모지'·'하트 이모지'·'엄지 척 이모지'도 됩니다. "
                + "'마침표를'처럼 조사가 붙으면 글자 그대로 적습니다.");
        toggle("추임새 빼기", Store.flagOn(this, "strip_fillers", true), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setFlagOn(MainActivity.this, "strip_fillers", checked);
            }
        });
        hint("'음', '어', '으' 같은 소리와 문장 맨 앞의 '저기', '그러니까'를 빼고 넣습니다. "
                + "'저기 있는', '음악'처럼 뜻이 있는 말은 그대로 둡니다.");
        toggle("자동 문장부호 (안드로이드 13 이상)", Store.flagOn(this, "auto_punct", false), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setFlagOn(MainActivity.this, "auto_punct", checked);
            }
        });
        hint("말의 쉼을 보고 엔진이 마침표·물음표를 스스로 넣습니다. 구글 음성 엔진 등 지원하는 엔진에서만 됩니다.");
        rowEngine = row("음성 인식 엔진", "변경", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                chooseEngine();
            }
        });
        hint("인식이 잘 안 되면 다른 엔진으로 바꿔 보세요. 음성은 고른 엔진(구글·삼성 등)이 처리하며, "
                + "이 앱은 'AI 교정'을 켜지 않는 한 어떤 내용도 인터넷으로 보내지 않습니다.");
        toggle("인터넷 없이 받아쓰기", Store.flagOn(this, "offline_only", false), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setFlagOn(MainActivity.this, "offline_only", checked);
            }
        });
        hint("음성을 엔진 회사 서버로 보내지 않고 휴대폰 안에서만 알아듣게 합니다 (민감한 내용용). "
                + "휴대폰에 한국어 오프라인 음성팩이 있어야 하며, 없으면 받으라는 안내가 나옵니다. 서버보다 조금 덜 정확할 수 있습니다.");
        toggle("한·영 자동 감지 (안드로이드 14 이상)", Store.flagOn(this, "lang_detect", false), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setFlagOn(MainActivity.this, "lang_detect", checked);
            }
        });
        hint("한국어와 영어를 섞어 말할 때 엔진이 언어를 스스로 바꿔 적습니다. 지원하는 엔진(구글)에서만 됩니다.");

        section("고급 교정 모델 (Kiwi)");
        hint("한국어 형태소 분석기 Kiwi(Apache 2.0, github.com/bab2min/Kiwi)로 오타를 한 번 더 찾습니다. "
                + "☰ → ✓ 맞춤법 검사와 낱말을 눌러 바른 말 보기에 쓰이고, 타이핑 중에는 쓰지 않아 키보드가 느려지지 않습니다. "
                + "모델은 약 90MB라 와이파이에서 내려받기를 권합니다. 내려받은 뒤에는 인터넷 없이 휴대폰 안에서만 돌아갑니다.");
        rowKiwi = row("Kiwi 모델", "내려받기", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                if (KiwiService.modelReady(MainActivity.this)) confirmDeleteKiwi();
                else downloadKiwi();
            }
        });
        kiwiToggle = toggle("Kiwi로 한 번 더 고치기", Store.flagOn(this, "kiwi_on", false),
                new CompoundButton.OnCheckedChangeListener() {
                    @Override
                    public void onCheckedChanged(CompoundButton b, boolean checked) {
                        if (checked && !KiwiService.modelReady(MainActivity.this)) {
                            b.setChecked(false);
                            Toast.makeText(MainActivity.this, "먼저 Kiwi 모델을 내려받아 주세요", Toast.LENGTH_LONG).show();
                            return;
                        }
                        Store.setFlagOn(MainActivity.this, "kiwi_on", checked);
                    }
                });

        section("AI 교정 (인터넷 사용 · 기본 꺼짐)");
        toggle("AI 교정 쓰기", Store.isAiOn(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setAiOn(MainActivity.this, checked);
            }
        });
        hint("켜면 키보드 ☰ 메뉴에 '✨ AI 교정', '✍ 다듬기'(구어체→문어체, 추임새 빼기), '📧 메일체', '🌐 영어로'가 생깁니다. "
                + "누를 때만 고른 글(없으면 커서 앞의 글, 최대 1,500자)을 Anthropic의 Claude로 보내 바꿔 받고, 바로 ⌫를 누르면 되돌립니다. "
                + "누르지 않으면 아무것도 보내지 않습니다. 주민번호·전화번호는 가려서 보내지만, 환자 이름 등 민감한 정보가 담긴 글에는 쓰지 마세요. "
                + "사용료는 넣은 API 키의 계정에 청구됩니다.");
        rowAiKey = row("API 키", "입력", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                editAiKey();
            }
        });
        rowAiModel = row("AI 모델", "변경", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                choose("AI 모델", AI_MODELS, Store.getAiModel(MainActivity.this), new Pick() {
                    @Override
                    public void picked(int which) {
                        Store.setAiModel(MainActivity.this, which);
                    }
                });
            }
        });

        rowAiAuto = row("말할 때마다 AI 자동 처리", "변경", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                final int[] modes = {0, AiClient.POLISH, AiClient.ENGLISH, AiClient.JAPANESE};
                int cur = 0;
                for (int i = 0; i < modes.length; i++) if (modes[i] == Store.getAiAuto(MainActivity.this)) cur = i;
                choose("말할 때마다 AI 자동 처리", AI_AUTO, cur, new Pick() {
                    @Override
                    public void picked(int which) {
                        Store.setAiAuto(MainActivity.this, modes[which]);
                    }
                });
            }
        });
        hint("켜면 말로 넣은 문장마다 Claude로 보내 다듬거나 번역한 글로 바꿉니다 (한국어로 말하면 영어로 들어가는 식). "
                + "말할 때마다 내용이 나가므로 꼭 필요할 때만 켜세요. 보안 모드인 칸에서는 하지 않습니다.");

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
        rowShortcuts = row("텍스트 단축어", "관리", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                openList(Store.SHORTCUTS);
            }
        });
        Row saveFile = row("백업 파일로 저장", "저장", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT);
                i.addCategory(Intent.CATEGORY_OPENABLE);
                i.setType("application/json");
                java.util.Calendar c = java.util.Calendar.getInstance();
                i.putExtra(Intent.EXTRA_TITLE, String.format(java.util.Locale.KOREA, "말로쓰는키보드_백업_%04d%02d%02d.json",
                        c.get(java.util.Calendar.YEAR), c.get(java.util.Calendar.MONTH) + 1, c.get(java.util.Calendar.DAY_OF_MONTH)));
                try {
                    startActivityForResult(i, REQ_SAVE);
                } catch (RuntimeException e) {
                    Toast.makeText(MainActivity.this, "파일 저장 화면을 열 수 없습니다", Toast.LENGTH_LONG).show();
                }
            }
        });
        saveFile.state.setText("설정·문구·사전·단축어·배운 낱말을 파일 하나로 (휴대폰 바꿀 때)");
        Row openFile = row("백업 파일 불러오기", "열기", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
                i.addCategory(Intent.CATEGORY_OPENABLE);
                i.setType("*/*");
                try {
                    startActivityForResult(i, REQ_OPEN);
                } catch (RuntimeException e) {
                    Toast.makeText(MainActivity.this, "파일 여는 화면을 열 수 없습니다", Toast.LENGTH_LONG).show();
                }
            }
        });
        openFile.state.setText("저장해 둔 백업으로 되돌립니다. PC 프로그램에서 저장한 파일을 열면 문구·사전을 더합니다");
        Row backup = row("백업", "복사", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                copyBackup();
            }
        });
        backup.state.setText("백업 내용을 글자로 복사합니다 (메모 앱 보관용)");
        Row restore = row("복원", "붙여넣기", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                restoreBackup();
            }
        });
        restore.state.setText("복사해 둔 백업으로 되돌립니다");

        TextView footer = new TextView(this);
        footer.setGravity(Gravity.CENTER);
        footer.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        footer.setTextColor(getColor(R.color.app_sub));
        footer.setText("개발자 노상엽 · 버전 " + versionName());
        LinearLayout.LayoutParams flp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        flp.topMargin = dp(32);
        box.addView(footer, flp);

        if (Updater.enabled(this)) {
            askNotifyPermission();
            if (Updater.due(this, 6)) checkUpdate(false);
            else if (Updater.newer(this) && !getIntent().getBooleanExtra(Updater.EXTRA_UPDATE, false)) offerUpdate(Updater.known(this));
        }
        if (getIntent().getBooleanExtra(Updater.EXTRA_UPDATE, false)) {
            if (Updater.newer(this)) startUpdate(Updater.known(this));
            else checkUpdate(true);
        }
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        if (intent.getBooleanExtra(Updater.EXTRA_UPDATE, false) && Updater.newer(this)) startUpdate(Updater.known(this));
    }

    // ───────────────────────── 새 버전 ─────────────────────────

    private void askNotifyPermission() {
        if (android.os.Build.VERSION.SDK_INT < 33
                || checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED) return;
        if (Store.flagOn(this, "noti_asked", false)) return;           // 한 번만 묻는다
        Store.setFlagOn(this, "noti_asked", true);
        requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, REQ_NOTI);
    }

    private void showUpdateState() {
        if (rowUpdate == null) return;
        int cur = Updater.current(this), latest = Updater.known(this);
        if (updateBusy) return;
        if (latest > cur) {
            rowUpdate.state.setText("새 버전 1.0." + latest + "이 있습니다 (지금 1.0." + cur + ")");
            rowUpdate.button.setText("설치");
        } else {
            rowUpdate.state.setText("지금 1.0." + cur + (latest > 0 ? " · 최신 버전입니다" : ""));
            rowUpdate.button.setText("확인");
        }
    }

    /** 인터넷으로 확인. loud면 결과를 늘 알리고, 아니면 새 버전일 때만 묻는다. */
    private void checkUpdate(final boolean loud) {
        if (updateBusy) return;
        updateBusy = true;
        rowUpdate.state.setText("확인하는 중…");
        new Thread(new Runnable() {
            @Override
            public void run() {
                final int latest = Updater.check(MainActivity.this);
                runOnUiThread(new Runnable() {
                    @Override
                    public void run() {
                        updateBusy = false;
                        if (isFinishing()) return;
                        showUpdateState();
                        if (latest < 0) {
                            if (loud) Toast.makeText(MainActivity.this, "확인하지 못했습니다. 인터넷 연결을 확인해 주세요", Toast.LENGTH_LONG).show();
                        } else if (latest > Updater.current(MainActivity.this)) {
                            offerUpdate(latest);
                        } else if (loud) {
                            Toast.makeText(MainActivity.this, "지금 최신 버전입니다", Toast.LENGTH_SHORT).show();
                        }
                    }
                });
            }
        }, "update-check").start();
    }

    private void offerUpdate(final int latest) {
        new AlertDialog.Builder(this)
                .setTitle("새 버전 1.0." + latest)
                .setMessage("새 버전이 나왔습니다. 지금 설치할까요?\n설정·사전·문구는 그대로 남습니다.")
                .setPositiveButton("설치", new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface d, int w) {
                        startUpdate(latest);
                    }
                })
                .setNegativeButton("나중에", null)
                .show();
    }

    private void startUpdate(final int latest) {
        if (updateBusy) return;
        if (!Updater.canInstall(this)) {
            new AlertDialog.Builder(this)
                    .setTitle("설치 허용이 한 번 필요합니다")
                    .setMessage("다음 화면에서 '이 출처 허용'(또는 '출처를 알 수 없는 앱 설치')을 켜고 뒤로 돌아오면 바로 설치가 이어집니다.")
                    .setPositiveButton("허용하러 가기", new DialogInterface.OnClickListener() {
                        @Override
                        public void onClick(DialogInterface d, int w) {
                            pendingInstall = latest;
                            startActivity(Updater.allowIntent(MainActivity.this));
                        }
                    })
                    .setNegativeButton("취소", null)
                    .show();
            return;
        }
        updateBusy = true;
        rowUpdate.button.setEnabled(false);
        rowUpdate.state.setText("새 버전 받는 중…");
        new Thread(new Runnable() {
            @Override
            public void run() {
                String err = null;
                try {
                    Updater.download(MainActivity.this, latest, new Updater.Progress() {
                        @Override
                        public void on(final int percent) {
                            runOnUiThread(new Runnable() {
                                @Override
                                public void run() {
                                    rowUpdate.state.setText("새 버전 받는 중… " + percent + "%");
                                }
                            });
                        }
                    });
                } catch (Exception e) {
                    err = e.getMessage() == null ? e.toString() : e.getMessage();
                }
                final String fail = err;
                runOnUiThread(new Runnable() {
                    @Override
                    public void run() {
                        updateBusy = false;
                        rowUpdate.button.setEnabled(true);
                        showUpdateState();
                        if (isFinishing()) return;
                        if (fail != null) {
                            new AlertDialog.Builder(MainActivity.this)
                                    .setTitle("새 버전을 받지 못했습니다")
                                    .setMessage(fail + "\n\n인터넷 연결을 확인하거나, 내려받기 페이지에서 직접 받아 설치하세요.")
                                    .setPositiveButton("내려받기 페이지", new DialogInterface.OnClickListener() {
                                        @Override
                                        public void onClick(DialogInterface d, int w) {
                                            startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(Updater.PAGE)));
                                        }
                                    })
                                    .setNegativeButton("닫기", null)
                                    .show();
                            return;
                        }
                        try {
                            Updater.install(MainActivity.this);
                        } catch (Exception e) {
                            Toast.makeText(MainActivity.this, "설치 화면을 열지 못했습니다", Toast.LENGTH_LONG).show();
                        }
                    }
                });
            }
        }, "update-download").start();
    }

    @Override
    protected void onResume() {
        super.onResume();
        refresh();
        showUpdateState();
        if (pendingInstall > 0 && Updater.canInstall(this)) {
            int b = pendingInstall;
            pendingInstall = 0;
            startUpdate(b);
        }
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
        rowHaptic.state.setText(HAPTIC_LABELS[Store.getHapticLevel(this)]);
        rowMicPos.state.setText(Store.isMicShown(this) ? MIC_LABELS[Store.getMicPlace(this)] : "꺼짐");
        rowHeight.state.setText(new String[]{"낮게", "보통", "높게"}[Store.getHeight(this)]);
        rowTheme.state.setText(new String[]{"휴대폰 설정 따라", "밝게", "어둡게"}[Store.getTheme(this)]);
        rowWords.state.setText(new Words(this).size() + "개 기억 중");
        int ms = Store.getSilenceMs(this);
        rowSilence.state.setText(ms == 0 ? "끄지 않음 (1분 동안 말이 없으면 끔)" : (ms / 1000) + "초 동안 말이 없으면 끔");
        rowTop.state.setText("numbers".equals(Store.getTopRow(this)) ? "숫자 (1~0)" : "자주 쓰는 문구 (인사말 등)");
        rowLayout.state.setText("qwerty".equals(Store.getKoLayout(this)) ? "쿼티 (두벌식)" : "천지인");
        mark(rowEnable, isEnabled(), "사용 중", "꺼져 있음");
        mark(rowMic, hasMic(), "허용됨", "허용 필요");
        mark(rowPick, isSelected(), "기본 키보드로 쓰는 중", "다른 키보드를 쓰는 중");
        rowEngine.state.setText(engineLabel(Store.getEngine(this)));
        rowPhrases.state.setText(Store.getList(this, Store.PHRASES).size() + "개 등록됨");
        rowDict.state.setText(Store.getList(this, Store.DICT).size() + "개 등록됨");
        rowLatency.state.setText(Store.latencyText(this));
        boolean kiwiReady = KiwiService.modelReady(this);
        rowKiwi.state.setText(kiwiReady ? "내려받음 (v0.25.0)" : "없음 · 약 90MB");
        rowKiwi.button.setText(kiwiReady ? "지우기" : "내려받기");
        if (!kiwiReady && kiwiToggle.isChecked()) kiwiToggle.setChecked(false);
        String key = Store.getAiKey(this);
        rowAiKey.state.setText(key.isEmpty() ? "넣지 않음" : "넣음 (…" + key.substring(Math.max(0, key.length() - 4)) + ")");
        rowAiModel.state.setText(AI_MODELS[Store.getAiModel(this) == 1 ? 1 : 0]);
        int aiAuto = Store.getAiAuto(this);
        rowAiAuto.state.setText(aiAuto == AiClient.POLISH ? AI_AUTO[1] : aiAuto == AiClient.ENGLISH ? AI_AUTO[2]
                : aiAuto == AiClient.JAPANESE ? AI_AUTO[3] : AI_AUTO[0]);
        rowShortcuts.state.setText(Store.getList(this, Store.SHORTCUTS).size() + "개 등록됨");
        rowKeyText.state.setText(KEY_TEXT_LABELS[Math.max(0, Math.min(3, Store.getKeyText(this)))]);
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

    private static final String[] HAPTIC_LABELS = {"끔", "약하게 (기본)", "보통", "강하게"};
    private static final String[] MIC_LABELS = {"위 줄 왼쪽 (기본)", "위 줄 오른쪽", "숫자키(!#1) 옆"};

    private interface Pick {
        void picked(int which);
    }

    private void choose(String title, String[] labels, int checked, final Pick pick) {
        new AlertDialog.Builder(this)
                .setTitle(title)
                .setSingleChoiceItems(labels, checked, new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface dialog, int which) {
                        pick.picked(which);
                        dialog.dismiss();
                        refresh();
                    }
                })
                .setNegativeButton("취소", null)
                .show();
    }

    private void chooseSilence() {
        final int[] values = {1000, 2000, 3000, 5000, 0};
        String[] labels = {"1초", "2초 (기본)", "3초", "5초", "끄지 않음"};
        int now = Store.getSilenceMs(this);
        int checked = 1;
        for (int i = 0; i < values.length; i++) if (values[i] == now) checked = i;
        new AlertDialog.Builder(this)
                .setTitle("말이 멈추면 마이크 끄기")
                .setSingleChoiceItems(labels, checked, new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface dialog, int which) {
                        Store.setSilenceMs(MainActivity.this, values[which]);
                        dialog.dismiss();
                        refresh();
                    }
                })
                .setNegativeButton("취소", null)
                .show();
    }

    private void chooseTopRow() {
        final String[] values = {"phrases", "numbers"};
        String[] labels = {"자주 쓰는 문구 (인사말 등)", "숫자 (1~0)"};
        int checked = "numbers".equals(Store.getTopRow(this)) ? 1 : 0;
        new AlertDialog.Builder(this)
                .setTitle("키보드 위 줄")
                .setSingleChoiceItems(labels, checked, new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface dialog, int which) {
                        Store.setTopRow(MainActivity.this, values[which]);
                        dialog.dismiss();
                        refresh();
                    }
                })
                .setNegativeButton("취소", null)
                .show();
    }

    private void chooseLayout() {
        final String[] values = {"cji", "qwerty"};
        String[] labels = {"천지인", "쿼티 (두벌식)"};
        int checked = "qwerty".equals(Store.getKoLayout(this)) ? 1 : 0;
        new AlertDialog.Builder(this)
                .setTitle("한글 자판")
                .setSingleChoiceItems(labels, checked, new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface dialog, int which) {
                        Store.setKoLayout(MainActivity.this, values[which]);
                        dialog.dismiss();
                        refresh();
                    }
                })
                .setNegativeButton("취소", null)
                .show();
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

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (resultCode != RESULT_OK || data == null || data.getData() == null) return;
        Uri uri = data.getData();
        if (requestCode == REQ_SAVE) {
            try (java.io.OutputStream out = getContentResolver().openOutputStream(uri, "wt")) {
                if (out == null) throw new java.io.IOException();
                out.write(Store.exportAll(this).getBytes(java.nio.charset.StandardCharsets.UTF_8));
                Toast.makeText(this, "백업 파일을 저장했습니다", Toast.LENGTH_LONG).show();
            } catch (Exception e) {
                Toast.makeText(this, "저장하지 못했습니다", Toast.LENGTH_LONG).show();
            }
        } else if (requestCode == REQ_OPEN) {
            try (java.io.InputStream in = getContentResolver().openInputStream(uri)) {
                if (in == null) throw new java.io.IOException();
                java.io.ByteArrayOutputStream buf = new java.io.ByteArrayOutputStream();
                byte[] b = new byte[8192];
                int n;
                while ((n = in.read(b)) > 0 && buf.size() < 5_000_000) buf.write(b, 0, n);
                boolean ok = Store.importAll(this, buf.toString("UTF-8"));
                Toast.makeText(this, ok ? "백업으로 되돌렸습니다" : "말로 쓰는 키보드 백업 파일이 아닙니다",
                        Toast.LENGTH_LONG).show();
                refresh();
            } catch (Exception e) {
                Toast.makeText(this, "파일을 읽지 못했습니다", Toast.LENGTH_LONG).show();
            }
        }
    }

    // ───────────────────────── Kiwi 모델 내려받기 ─────────────────────────

    private void downloadKiwi() {
        final TextView msg = new TextView(this);
        msg.setPadding(dp(24), dp(16), dp(24), dp(8));
        msg.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        msg.setText("내려받기 준비 중…");
        final AlertDialog dlg = new AlertDialog.Builder(this)
                .setTitle("Kiwi 모델 내려받기")
                .setView(msg)
                .setCancelable(false)
                .setNegativeButton("그만두기", null)
                .create();
        final boolean[] cancel = {false};
        dlg.setOnShowListener(new DialogInterface.OnShowListener() {
            @Override
            public void onShow(DialogInterface d) {
                dlg.getButton(AlertDialog.BUTTON_NEGATIVE).setOnClickListener(new View.OnClickListener() {
                    @Override
                    public void onClick(View v) {
                        cancel[0] = true;
                        dlg.dismiss();
                    }
                });
            }
        });
        dlg.show();
        new Thread(new Runnable() {
            @Override
            public void run() {
                String error = null;
                java.io.File tmp = new java.io.File(getFilesDir(), "kiwi_model_tmp");
                deleteTree(tmp);
                try {
                    java.net.HttpURLConnection c = (java.net.HttpURLConnection) new java.net.URL(KIWI_URL).openConnection();
                    c.setInstanceFollowRedirects(true);
                    c.setConnectTimeout(15000);
                    c.setReadTimeout(30000);
                    int code = c.getResponseCode();
                    if (code != 200) throw new java.io.IOException("서버 응답 " + code);
                    final long total = c.getContentLengthLong();
                    final long[] got = {0};
                    java.io.InputStream raw = new java.io.FilterInputStream(c.getInputStream()) {
                        long last;

                        @Override
                        public int read(byte[] b, int off, int len) throws java.io.IOException {
                            if (cancel[0]) throw new java.io.IOException("그만둠");
                            int n = super.read(b, off, len);
                            if (n > 0) {
                                got[0] += n;
                                long now = System.currentTimeMillis();
                                if (now - last > 300) {
                                    last = now;
                                    final String t = total > 0
                                            ? String.format(java.util.Locale.KOREA, "내려받는 중… %d%% (%dMB / %dMB)",
                                            got[0] * 100 / total, got[0] >> 20, total >> 20)
                                            : String.format(java.util.Locale.KOREA, "내려받는 중… %dMB", got[0] >> 20);
                                    runOnUiThread(new Runnable() {
                                        @Override
                                        public void run() {
                                            msg.setText(t);
                                        }
                                    });
                                }
                            }
                            return n;
                        }
                    };
                    untarGz(raw, tmp);
                    c.disconnect();
                    if (!new java.io.File(tmp, "default.dict").exists()) throw new java.io.IOException("모델 파일이 없습니다");
                    java.io.File dest = KiwiService.modelDir(MainActivity.this);
                    deleteTree(dest);
                    if (!tmp.renameTo(dest)) throw new java.io.IOException("저장하지 못했습니다");
                } catch (Exception e) {
                    error = e.getMessage();
                    deleteTree(tmp);
                }
                final String err = error;
                runOnUiThread(new Runnable() {
                    @Override
                    public void run() {
                        if (dlg.isShowing()) dlg.dismiss();
                        if (err == null) {
                            Store.setFlagOn(MainActivity.this, "kiwi_on", true);
                            kiwiToggle.setChecked(true);
                            Toast.makeText(MainActivity.this, "Kiwi 모델을 내려받았습니다. ☰ → ✓ 맞춤법 검사에서 쓰입니다",
                                    Toast.LENGTH_LONG).show();
                        } else if (!cancel[0]) {
                            Toast.makeText(MainActivity.this, "내려받지 못했습니다: " + err, Toast.LENGTH_LONG).show();
                        }
                        refresh();
                    }
                });
            }
        }, "kiwi-download").start();
    }

    /** tar.gz 를 풀어 파일들을 dir 바로 아래에 둔다 (폴더 구조는 빼고 파일 이름만). */
    private static void untarGz(java.io.InputStream in, java.io.File dir) throws java.io.IOException {
        if (!dir.mkdirs() && !dir.isDirectory()) throw new java.io.IOException("폴더를 만들지 못했습니다");
        java.io.InputStream z = new java.io.BufferedInputStream(new java.util.zip.GZIPInputStream(in, 65536), 65536);
        byte[] header = new byte[512];
        byte[] buf = new byte[65536];
        while (true) {
            if (!readFully(z, header)) break;
            boolean empty = true;
            for (byte b : header) if (b != 0) { empty = false; break; }
            if (empty) break;
            String name = cstr(header, 0, 100);
            String prefix = cstr(header, 345, 155);
            if (!prefix.isEmpty()) name = prefix + "/" + name;
            long size = Long.parseLong(cstr(header, 124, 12).trim().isEmpty() ? "0" : cstr(header, 124, 12).trim(), 8);
            char type = (char) header[156];
            long padded = (size + 511) / 512 * 512;
            String base = name.substring(name.lastIndexOf('/') + 1);
            boolean file = (type == '0' || type == 0) && !base.isEmpty() && !base.startsWith("._");
            java.io.OutputStream out = file ? new java.io.FileOutputStream(new java.io.File(dir, base)) : null;
            try {
                long left = padded;
                long write = size;
                while (left > 0) {
                    int n = z.read(buf, 0, (int) Math.min(buf.length, left));
                    if (n < 0) throw new java.io.EOFException();
                    if (out != null && write > 0) out.write(buf, 0, (int) Math.min(n, write));
                    write -= n;
                    left -= n;
                }
            } finally {
                if (out != null) out.close();
            }
        }
    }

    private static boolean readFully(java.io.InputStream in, byte[] b) throws java.io.IOException {
        int off = 0;
        while (off < b.length) {
            int n = in.read(b, off, b.length - off);
            if (n < 0) return false;
            off += n;
        }
        return true;
    }

    private static String cstr(byte[] b, int off, int len) {
        int end = off;
        while (end < off + len && b[end] != 0) end++;
        return new String(b, off, end - off, java.nio.charset.StandardCharsets.UTF_8);
    }

    private static void deleteTree(java.io.File f) {
        if (f == null || !f.exists()) return;
        java.io.File[] kids = f.listFiles();
        if (kids != null) for (java.io.File k : kids) deleteTree(k);
        f.delete();
    }

    private void confirmDeleteKiwi() {
        new AlertDialog.Builder(this)
                .setTitle("Kiwi 모델 지우기")
                .setMessage("내려받은 Kiwi 모델(약 110MB)을 지웁니다. 다시 쓰려면 다시 내려받아야 합니다.")
                .setPositiveButton("지우기", new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface dialog, int which) {
                        Store.setFlagOn(MainActivity.this, "kiwi_on", false);
                        deleteTree(KiwiService.modelDir(MainActivity.this));
                        refresh();
                    }
                })
                .setNegativeButton("취소", null)
                .show();
    }

    private void editAiKey() {
        final EditText input = new EditText(this);
        input.setHint("sk-ant-로 시작하는 API 키");
        input.setSingleLine(true);
        input.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        LinearLayout wrap = new LinearLayout(this);
        wrap.setPadding(dp(20), dp(8), dp(20), 0);
        wrap.addView(input, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));
        new AlertDialog.Builder(this)
                .setTitle("Claude API 키")
                .setMessage("console.anthropic.com에서 만든 키를 붙여 넣으세요. 이 휴대폰에만 저장되고 백업 파일에는 들어가지 않습니다.")
                .setView(wrap)
                .setPositiveButton("저장", new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface dialog, int which) {
                        Store.setAiKey(MainActivity.this, input.getText().toString());
                        refresh();
                    }
                })
                .setNeutralButton("지우기", new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface dialog, int which) {
                        Store.setAiKey(MainActivity.this, "");
                        refresh();
                    }
                })
                .setNegativeButton("취소", null)
                .show();
    }

    private void showHabits() {
        List<String> list = new Words(this).habits(15);
        StringBuilder sb = new StringBuilder();
        if (list.isEmpty()) sb.append("아직 고친 기록이 없습니다. 키보드로 글을 쓰다 보면 여기에 쌓입니다.");
        for (String s : list) sb.append(s).append('\n');
        new AlertDialog.Builder(this)
                .setTitle("자주 내는 오타")
                .setMessage(sb.toString().trim())
                .setPositiveButton("확인", null)
                .show();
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
                .setMessage("지금 설정·문구·사전 등은 백업 내용으로 바뀝니다.")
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

    private Switch toggle(String title, boolean checked, CompoundButton.OnCheckedChangeListener listener) {
        Switch sw = new Switch(this);
        sw.setText(title);
        sw.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
        sw.setTextColor(0xFF1B1F26);
        sw.setChecked(checked);
        sw.setMinHeight(dp(56));
        sw.setOnCheckedChangeListener(listener);
        box.addView(sw, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));
        return sw;
    }
}
