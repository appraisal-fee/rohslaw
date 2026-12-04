package com.rohslaw.voicekeyboard;

import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 처음부터 들어 있는 교정 자료.
 * 1) 자주 틀리는 맞춤법 (언제 써도 틀린 꼴만 고친다: 됬→됐, 할께→할게, 몇일→며칠 등)
 * 2) 자주 쓰는 낱말 (배운 낱말이 적은 처음에도 오타를 고칠 수 있게 하는 기본 낱말장)
 */
final class Typos {

    private Typos() {
    }

    /** {찾을 꼴(정규식), 바꿀 말}. 낱말 하나에만 적용한다. */
    private static final String[][] RULES = {
            {"됬", "됐"}, {"뵜", "뵀"},
            {"되요$", "돼요"}, {"되서$", "돼서"}, {"되야", "돼야"}, {"^뵈요$", "봬요"}, {"^뵈서$", "봬서"},
            {"^않되요$", "안 돼요"}, {"^않돼", "안 돼"}, {"^않되", "안 되"},
            {"^몇일", "며칠"}, {"^어떻해", "어떻게"}, {"^어떻하", "어떡하"}, {"^오랫만", "오랜만"},
            {"^금새", "금세"}, {"^웬지", "왠지"}, {"^왠만", "웬만"}, {"^왠일", "웬일"},
            {"^일일히", "일일이"}, {"^깨끗히", "깨끗이"}, {"^곰곰히", "곰곰이"}, {"^틈틈히", "틈틈이"},
            {"^번번히", "번번이"}, {"^따뜻히", "따뜻이"}, {"^솔직이", "솔직히"}, {"^꼼꼼이", "꼼꼼히"},
            {"^역활", "역할"}, {"^희안", "희한"}, {"^어의없", "어이없"}, {"^설겆이", "설거지"},
            {"^구지$", "굳이"}, {"^얼만큼", "얼마큼"}, {"^내노라", "내로라"}, {"^회손", "훼손"},
            {"^대채", "대체"}, {"^어짜피", "어차피"}, {"^몇칠", "며칠"},
            {"^우뢰", "우레"}, {"^개념치", "개의치"}, {"^궁시렁", "구시렁"}, {"^짜집기", "짜깁기"},
            {"^건들이", "건드리"}, {"^움추", "움츠"},
            {"^서슴치", "서슴지"}, {"^삼가하", "삼가"},
            {"^할려고", "하려고"}, {"^갈려고", "가려고"}, {"^볼려고", "보려고"}, {"^올려고", "오려고"},
            {"^줄려고", "주려고"}, {"^먹을려고", "먹으려고"},
            // 문법: 되/돼, 안/않, 이었/이였, -고요, 띄어 써야 하는 말
            {"돼었", "되었"}, {"돼고$", "되고"}, {"돼는", "되는"}, {"돼면$", "되면"}, {"돼니", "되니"},
            {"돼지만", "되지만"}, {"됀", "된"}, {"됄", "될"},
            {"^않해", "안 해"}, {"^않하", "안 하"}, {"^않가", "안 가"}, {"^않와", "안 와"}, {"^않먹", "안 먹"},
            {"^않보", "안 보"}, {"^않갈", "안 갈"}, {"^않할", "안 할"}, {"^않줘", "안 줘"},
            {"지안(?=[아았고는을으])", "지 않"},
            {"이였", "이었"}, {"아니예요", "아니에요"}, {"아니였", "아니었"},
            {"구요$", "고요"}, {"^바래요$", "바라요"}, {"^바랬", "바랐"},
            {"것같", "것 같"}, {"거같", "거 같"}, {"^수(있|없)", "수 $1"},
            {"^thier$", "their"}, {"^recieve", "receive"}, {"^seperate", "separate"}, {"^definately$", "definitely"},
            {"^untill$", "until"}, {"^occured$", "occurred"}, {"^tommorow$", "tomorrow"}, {"^tommorrow$", "tomorrow"},
            {"^accomodate", "accommodate"}, {"^wich$", "which"}, {"^becuase$", "because"}, {"^beleive", "believe"},
    };

    private static final Pattern[] PATTERNS = new Pattern[RULES.length];

    static {
        for (int i = 0; i < RULES.length; i++) PATTERNS[i] = Pattern.compile(RULES[i][0]);
    }

    /** 받침 있는 말 뒤 / 없는 말 뒤에 오는 조사 짝 (긴 것부터). */
    private static final String[][] PARTICLES = {
            {"이에요", "예요"}, {"이라고", "라고"}, {"이랑", "랑"}, {"으로", "로"},
            {"을", "를"}, {"은", "는"}, {"과", "와"}, {"이", "가"},
    };

    /**
     * 문법: 받침에 맞지 않는 조사를 고친다 (책를 → 책을, 학생와 → 학생과, 사과은 → 사과는, 서울으로 → 서울로).
     * 앞말이 사전의 두 글자 이상 낱말일 때만 고치고, 낱말 전체가 사전에 있으면(가을·사과 등) 건드리지 않는다.
     */
    static String particles(String w, Speller sp) {
        if (sp == null || w.length() < 3 || sp.contains(w)) return null;
        for (String[] p : PARTICLES) {
            for (int k = 0; k < 2; k++) {
                String part = p[k];
                if (!w.endsWith(part)) continue;
                String stem = w.substring(0, w.length() - part.length());
                if (stem.length() < 2) return null;
                char last = stem.charAt(stem.length() - 1);
                if (last < 0xAC00 || last > 0xD7A3) return null;
                int jong = (last - 0xAC00) % 28;
                String want = "으로".equals(p[0]) ? (jong == 0 || jong == 8 ? "로" : "으로") : jong != 0 ? p[0] : p[1];
                if (want.equals(part)) return null;
                if ("이".equals(part)) return null; // '이'는 다른 뜻(서술·이름 끝)일 때가 많아 고치지 않는다
                if (jong == 20) return null; // ㅆ받침(했·었·겠): 움직임 말의 끝이라 조사가 아니다 (기다렸는)
                if (sp.zipf(stem) < 3.5f) return null;
                return stem + want;
            }
        }
        return null;
    }

    /** 띄어 써야 하는 말: ㄹ받침 뒤의 '수 있/없', '때', '거(꺼)', '것' (할수있다 → 할 수 있다). */
    static String spacing(String w) {
        StringBuilder sb = null;
        for (int i = 0; i + 1 < w.length(); i++) {
            char c = w.charAt(i);
            if (c < 0xAC00 || c > 0xD7A3 || (c - 0xAC00) % 28 != 8) continue;
            String rest = w.substring(i + 1);
            String add = null;
            if (rest.startsWith("수있") || rest.startsWith("수없")) add = " 수 " + rest.substring(1);
            else if (rest.startsWith("때") && rest.length() <= 3) add = " " + rest;
            else if (rest.startsWith("꺼")) add = " 거" + rest.substring(1);
            else if (rest.startsWith("것") && rest.length() <= 4) add = " " + rest;
            if (add != null) {
                sb = new StringBuilder(w.substring(0, i + 1)).append(add);
                break;
            }
        }
        return sb == null ? null : sb.toString();
    }

    /** 맞춤법 규칙과 'ㄹ께 → ㄹ게'를 적용한다. 바뀐 것이 없으면 null. */
    static String spell(String w) {
        if (w == null || w.isEmpty()) return null;
        String s = w;
        String lower = w.toLowerCase();
        boolean latin = !lower.equals(w) || isLatin(w);
        for (int i = 0; i < RULES.length; i++) {
            Matcher m = PATTERNS[i].matcher(latin ? lower : s);
            if (m.find()) {
                if (latin) {
                    String fixed = m.replaceFirst(Matcher.quoteReplacement(RULES[i][1]));
                    if (Character.isUpperCase(w.charAt(0))) fixed = Character.toUpperCase(fixed.charAt(0)) + fixed.substring(1);
                    s = fixed;
                    lower = s.toLowerCase();
                } else {
                    s = m.replaceAll(RULES[i][1]);
                }
            }
        }
        s = lGe(s);
        return s.equals(w) ? null : s;
    }

    private static boolean isLatin(String w) {
        for (int i = 0; i < w.length(); i++) {
            char c = w.charAt(i);
            if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z'))) return false;
        }
        return true;
    }

    /** '할께(요)', '줄께', '갈께'처럼 ㄹ받침 뒤의 '께'로 끝나면 '게'로 고친다. */
    private static String lGe(String s) {
        int i = s.endsWith("께요") ? s.length() - 2 : s.endsWith("께") ? s.length() - 1 : -1;
        if (i <= 0) return s;
        char prev = s.charAt(i - 1);
        if (prev < 0xAC00 || prev > 0xD7A3 || (prev - 0xAC00) % 28 != 8) return s;
        return s.substring(0, i) + "게" + s.substring(i + 1);
    }

    /** 자주 쓰는 한글 글자 약 1,100자. 이 밖의 글자(괨·쨔·맗 등)가 섞이면 오타일 가능성이 높다. */
    private static final String COMMON =
            "가각간갇갈감갑값갓갔강갖같갚개객갠갤갬갭갯갰갱거걱건걷걸검겁것겉게겐겔겠겨격겪견결겸겹겼경곁계고곡곤곧골곰곱곳공과곽관괄" +
            "광괜괴굉교구국군굳굴굵굶굽궁권궐귀귄규균귤그극근글긁금급긋긍기긴길김깁깃깊까깍깎깐깔깜깝깡깥깨꺼꺾껍껏께껴꼈꼬꼭꼴꼼꼽꽁" +
            "꽂꽃꽉꽤꾸꾼꿀꿈꿔꿨뀌끄끈끊끌끓끔끗끝끼낀낄낌나낙낚난날낡남납낫났낭낮낯낱낳내낸낼냄냅냈냉냐냥너넉넌널넓넘넣네넥넨넬넷녀" +
            "녁년념녕녘노녹논놀놈농높놓놔놨뇌누눈눌눔뉘뉴느늑는늘늙능늦늬니닉닌닐님닙닛닝다닥닦단닫달닭닮담답닷당닿대댁댄댈댐댓더덕던" +
            "덜덤덥덧덩덮데덱덴델뎌도독돈돋돌돕동돼됐되된될됨됩두둑둔둘둠둡둥뒤뒷드득든듣들듬듭듯등디딕딘딜딩딪따딱딴딸땀땅때땐땜떠떡" +
            "떤떨떳떻떼또똑똥뚜뚫뛰뜨뜩뜬뜯뜰뜻띄띠라락란랄람랍랐랑래랙랜램랫량러럭런럴럼럽럿렀렁렇레렉렌렐렘려력련렬렴렵렷렸령례로록" +
            "론롤롬롭롯롱뢰료룡루룩룬룰룸룹룻뤄뤘류륙륜률륭르륵른를름릅릇릉리릭린릴림립릿링마막만많말맑맘맙맛망맞맡매맥맨맵맹머먹먼멀" +
            "멈멋멍메멘멜며면멸명몇모목몫몬몰몸몹못몽묘무묵묶문묻물뭄뭇뭐뭔뭘뭣므미믹민믿밀밉밋밍및밑바박밖반받발밝밟밤밥방밭배백밴뱀" +
            "뱃버벅번벌범법벗벙벚베벤벨벼벽변별볍병볕보복볶본볼봄봅봇봉봐봤뵈뵙부북분불붉붐붓붕붙뷰브븐블비빅빈빌빔빗빙빚빛빠빡빨빵빼" +
            "뺀뻐뻔뻗뼈뽀뽑뿌뿐뿔쁘쁜쁨삐사삭산살삶삼삽상샀새색샌샐샘생샤서석섞선설섬섭섯섰성세섹센셀셈셋셔션셨소속손솔솜솟송솥쇄쇠쇼" +
            "수숙순술숨숫숭숲쉬쉰쉽슈스슨슬슴습슷승시식신실싫심십싱싶싸싹싼쌀쌈쌍쌓써썩썰썼쏘쏟쑥쓰쓴쓸씀씌씨씩씬씹씻아악안앉않알앓암" +
            "압앗았앙앞애액앤앨앱앵야약얀얇양얘어억언얹얻얼엄업없엇었엉엌엎에엑엔엘엠여역연열엷염엽엿였영옆예옛오옥온올옮옳옷옹와완왈" +
            "왔왕왜외왼요욕용우욱운울움웁웃웅워원월웠웨웬위윗유육윤율융으은을음읍응의이익인일읽잃임입잇있잊잎자작잔잘잠잡잣장잦재잭잰" +
            "잴쟁저적전절젊점접젓정젖제젝젠젤져졌조족존졸좀좁종좋좌죄주죽준줄줌줍중줘줬쥐즈즉즌즐즘증지직진질짐집짓징짙짚짜짝짧짬째쨌" +
            "쩌쩍쪽쫓쭉쯤찌찍찜찡찢차착찬찮찰참찹창찾채책챙처척천철첨첩첫청체첼쳐쳤초촉촌총촬최추축춘출춤충춰취츠측층치칙친칠침칩칭카" +
            "칸칼캐캔캠커컨컬컴컵컷케켓켜켰코콘콜콤콩쾌쿠쿨퀴크큰클큼키킨킬킹타탁탄탈탑탓탔탕태택탠탬터턱턴털텅테텍텐텔템토톡톤톨톰통" +
            "퇴투툭툰툴툼퉁튀튜트특튼틀틈티틱틴틸팀팅파팍판팔팜팝팠팡패팩팬퍼퍽펀펄페펜펠펴편펼평폐포폭폰폴폼표푸푹푼풀품풍퓨프픈플픔" +
            "피픽핀필핏핑하학한할함합핫항해핵핸햄햇했행향허헌헐험헛헤헬혀혁현혈혐협혔형혜호혹혼홀홈홍화확환활황회획횟효후훈훌훨휘휴흉" +
            "흐흑흔흘흙흠흡흥흩희흰히힌힐힘힙" +
            "잖넹쟤걔봬뵀왠쬐찐짱쩔셩뎅쫌넵잼쌤";

    /** 낱말에 잘 안 쓰는 글자가 섞였는지 (있으면 오타로 보고 조금 더 과감하게 고친다). */
    static boolean hasRareSyllable(String w) {
        for (int i = 0; i < w.length(); i++) {
            char c = w.charAt(i);
            if (c >= 0xAC00 && c <= 0xD7A3 && COMMON.indexOf(c) < 0) return true;
        }
        return false;
    }

    // ───────── 이웃 키: 옆 키를 잘못 누른 오타는 반만 틀린 것으로 본다 ─────────

    // 글자마다 번호를 매겨 표로 찾는다 (키마다 새 글자열·상자를 만들지 않아 빠르고 메모리 정리가 없음).
    private static final byte[] IDX = new byte[0x3200];
    private static final float[] PX = new float[128], PY = new float[128];
    private static final boolean[] HAS_POS = new boolean[128];
    private static final boolean[][] NEARB = new boolean[128][128];
    private static int idxCount = 1;

    private static int idx(char c) {
        if (c >= IDX.length) return 0;
        if (IDX[c] == 0 && idxCount < 127) IDX[c] = (byte) idxCount++;
        return IDX[c];
    }

    static {
        for (char c = 'ㄱ'; c <= 'ㅣ'; c++) idx(c);
        for (char c = 'a'; c <= 'z'; c++) idx(c);
        // 쿼티(두벌식·영문) 키 위치: 윗줄 가운데 i+0.5, 가운뎃줄 j+1, 아랫줄 k+2 (반 칸씩 엇갈림)
        String[][] rows = {{"ㅂㅈㄷㄱㅅㅛㅕㅑㅐㅔ", "ㅁㄴㅇㄹㅎㅗㅓㅏㅣ", "ㅋㅌㅊㅍㅠㅜㅡ"},
                {"qwertyuiop", "asdfghjkl", "zxcvbnm"}};
        float[] off = {0.5f, 1f, 2f};
        for (String[] layout : rows) {
            for (int r = 0; r < 3; r++) {
                for (int i = 0; i < layout[r].length(); i++) {
                    int k = idx(layout[r].charAt(i));
                    PX[k] = i + off[r];
                    PY[k] = r;
                    HAS_POS[k] = true;
                }
            }
        }
        // 쌍자음·ㅒㅖ는 Shift를 놓친 것: 홑자모와 이웃
        near("ㄱㄲ", "ㄷㄸ", "ㅂㅃ", "ㅅㅆ", "ㅈㅉ", "ㅐㅒ", "ㅔㅖ");
        // 천지인: 같은 키에서 누른 횟수를 틀린 것 (ㄱ·ㅋ·ㄲ 등), 획 순서·개수를 틀린 모음
        for (String g : Hangul.CJI_CONSONANTS) {
            for (int a = 0; a < g.length(); a++) for (int b = a + 1; b < g.length(); b++) near("" + g.charAt(a) + g.charAt(b));
        }
        near("ㅏㅓ", "ㅗㅜ", "ㅑㅕ", "ㅛㅠ", "ㅐㅔ", "ㅒㅖ", "ㅏㅑ", "ㅓㅕ", "ㅗㅛ", "ㅜㅠ", "ㅡㅣ");
    }

    private static void near(String... pairs) {
        for (String p : pairs) {
            int a = idx(p.charAt(0)), b = idx(p.charAt(1));
            NEARB[a][b] = true;
            NEARB[b][a] = true;
        }
    }

    /** 두 자모를 바꿔 친 값: 같으면 0, 이웃 키·같은 키면 0.5, 아니면 1. */
    static float subCost(char a, char b) {
        if (a == b) return 0f;
        int ia = a < IDX.length ? IDX[a] : 0, ib = b < IDX.length ? IDX[b] : 0;
        if (ia == 0 || ib == 0) return 1f;
        if (NEARB[ia][ib]) return 0.5f;
        if (HAS_POS[ia] && HAS_POS[ib] && Math.abs(PY[ia] - PY[ib]) <= 1 && Math.abs(PX[ia] - PX[ib]) <= 1.01f
                && (a < 128) == (b < 128)) return 0.5f;
        return 1f;
    }

    /** 바꿔 친 값을 자리마다 다르게 줄 때 (손가락 위치·내 습관). i는 a 쪽 자리. */
    interface Sub {
        float cost(int i, char a, char b);
    }

    static float distance(String a, String b, float limit) {
        return distance(a, b, limit, null);
    }

    /** 스레드마다 한 번 만든 줄 세 개를 돌려 쓴다. */
    private static final ThreadLocal<float[][]> ROWS = new ThreadLocal<float[][]>() {
        @Override
        protected float[][] initialValue() {
            return new float[3][64];
        }
    };

    /** 자모 글 사이의 오타 거리 (이웃 키 반값, 빠짐·더함·자리바꿈 1). limit을 넘으면 일찍 그만둔다. */
    static float distance(String a, String b, float limit, Sub sub) {
        int la = a.length(), lb = b.length();
        if (Math.abs(la - lb) > limit) return limit + 1;
        float[][] rows = ROWS.get();
        if (lb + 1 > rows[0].length) {
            rows = new float[3][lb + 16];
            ROWS.set(rows);
        }
        float[] pp = rows[0], p = rows[1], cur = rows[2];
        for (int j = 0; j <= lb; j++) p[j] = j;
        for (int i = 1; i <= la; i++) {
            cur[0] = i;
            float rowMin = cur[0];
            char ca = a.charAt(i - 1);
            for (int j = 1; j <= lb; j++) {
                char cb = b.charAt(j - 1);
                float v = Math.min(p[j] + 1, cur[j - 1] + 1);
                float sc = ca == cb ? 0f : sub != null ? sub.cost(i - 1, ca, cb) : subCost(ca, cb);
                v = Math.min(v, p[j - 1] + sc);
                if (i > 1 && j > 1 && ca == b.charAt(j - 2) && a.charAt(i - 2) == cb) v = Math.min(v, pp[j - 2] + 1);
                cur[j] = v;
                if (v < rowMin) rowMin = v;
            }
            if (rowMin > limit) return limit + 1;
            float[] t = pp;
            pp = p;
            p = cur;
            cur = t;
        }
        return p[lb];
    }

    /** 일상·업무에서 자주 쓰는 말의 앞부분(어간). 뒤에 붙는 끝말(ENDINGS)은 그대로 두고 앞부분만 고친다. */
    static final Set<String> STEMS = new HashSet<>(Arrays.asList(
            "괜찮", "오타", "진짜", "정말", "그런데", "그러니까", "그래서", "그러면", "그렇", "그런", "이런", "저런", "어떤",
            "때문", "생각", "사람", "시간", "회사", "사무실", "선생님", "확인", "연락", "문제", "필요", "가능", "준비",
            "도착", "출발", "다음", "이번", "지금", "나중", "혹시", "아마", "오늘", "내일", "어제", "모르", "알았", "알겠",
            "재밌", "재미있", "맛있", "맛없", "좋아", "좋았", "좋겠", "싫어", "고마", "고맙", "미안", "죄송", "감사", "사랑",
            "보고싶", "걱정", "힘들", "피곤", "배고프", "배불", "졸려", "졸리", "바쁘", "바빠", "바빴", "늦었", "늦어",
            "빨리", "천천히", "잠깐", "조금", "많이", "너무", "아직", "벌써", "다시", "같이", "혼자", "우리", "어디", "언제",
            "무슨", "그냥", "진행", "회의", "자료", "보고", "결과", "내용", "사진", "파일", "메일", "전화", "문자", "카톡",
            "주소", "번호", "일정", "약속", "주말", "퇴근", "출근", "점심", "저녁", "아침", "밥", "커피", "날씨", "비가",
            "아프", "아파", "아팠", "괜히", "당연", "물론", "역시", "제발", "어쩌", "어떻", "그랬", "했었", "하겠",
            "했는", "했던", "하는", "하던", "있었", "없었", "있는", "없는", "있겠", "없겠", "되었", "됐", "되는", "될",
            "드릴", "드렸", "드리", "보내", "보냈", "받았", "받아", "받을", "주셔", "주시", "해주", "해드", "알려", "알아",
            "물어", "여쭤", "말씀", "부탁", "확실", "정확", "간단", "중요", "급하", "급해", "천만", "수고", "축하",
            "기다리", "기다려", "기다렸", "도와", "도움", "설명", "이해", "부족", "충분", "마음", "기분", "느낌", "상황",
            "문의", "요청", "답변", "회신", "전달", "공유", "수정", "변경", "취소", "예약", "접수", "제출", "신청", "처리",
            "검토", "완료", "참고", "안내", "공지", "담당", "업무", "직원", "고객", "환자", "보호자", "가족", "엄마", "아빠",
            "아들", "딸", "동생", "친구", "선배", "후배", "팀장", "과장", "부장", "실장", "원장", "교수", "대표", "사장"
    ));

    /** 앞부분 뒤에 붙는 끝말(조사·어미). 이 끝말로 끝나는 낱말만 앞부분을 고친다. */
    static final Set<String> ENDINGS = new HashSet<>(Arrays.asList(
            "", "은", "는", "이", "가", "을", "를", "도", "만", "요", "의", "에", "에서", "에게", "한테", "께", "로", "으로",
            "와", "과", "랑", "이랑", "하고", "까지", "부터", "보다", "처럼", "마다", "이나", "나", "이라도", "라도",
            "은듯", "는듯", "은데", "는데", "던데", "잖아", "잖아요", "지", "지요", "죠", "네", "네요", "다", "아", "어",
            "아요", "어요", "아서", "어서", "아도", "어도", "았어", "었어", "았어요", "었어요", "았다", "었다", "습니다",
            "습니까", "고", "게", "서", "면", "으면", "니까", "으니까", "다고", "대", "래", "라", "야", "이야", "예요",
            "이에요", "입니다", "이고", "이지", "인데", "인가", "인지", "해", "해요", "해서", "했어", "했어요", "했다",
            "하다", "한", "할", "함", "하게", "하면", "하니까", "하는", "하던", "합니다", "했습니다", "하세요", "해주세요",
            "기", "기로", "기도", "기는", "음", "을까", "을까요", "ㄹ까", "겠다", "겠어", "겠어요", "겠습니다", "던", "든",
            "다가", "다면", "자", "자요", "구나", "군요", "거든", "거든요", "는구나", "네용", "어용", "아용"
    ));

    /** 기본 낱말장: 자주 쓰는 인사·업무 말과 생활 낱말 (오타 교정의 바른 꼴로 쓴다). */
    static final Set<String> BASE = new HashSet<>(Arrays.asList(
            // 인사·감사·사과
            "안녕하세요", "안녕하십니까", "감사합니다", "감사드립니다", "고맙습니다", "죄송합니다", "죄송해요",
            "미안합니다", "수고하셨습니다", "수고하세요", "수고많으셨습니다", "반갑습니다", "축하합니다", "축하드립니다",
            "실례합니다", "괜찮습니다", "괜찮아요", "잘부탁드립니다", "좋은하루", "주말", "새해", "명절",
            // 업무 끝말
            "확인했습니다", "확인하겠습니다", "확인부탁드립니다", "확인해주세요", "확인했어요", "알겠습니다", "알겠어요",
            "부탁드립니다", "부탁합니다", "말씀드립니다", "말씀드렸습니다", "말씀하신", "연락드리겠습니다", "연락드렸습니다",
            "연락주세요", "연락주시면", "회신드리겠습니다", "회신부탁드립니다", "전달드리겠습니다", "전달했습니다",
            "보내드리겠습니다", "보내드렸습니다", "보내주세요", "보내주시면", "첨부합니다", "첨부했습니다", "첨부파일",
            "검토하겠습니다", "검토했습니다", "검토부탁드립니다", "진행하겠습니다", "진행했습니다", "진행중입니다",
            "처리하겠습니다", "처리했습니다", "처리되었습니다", "완료했습니다", "완료되었습니다", "참고하세요",
            "참고바랍니다", "공유드립니다", "공유합니다", "안내드립니다", "안내드리겠습니다", "문의드립니다", "문의사항",
            "요청드립니다", "요청하신", "협조부탁드립니다", "양해부탁드립니다", "도와주세요", "도와드리겠습니다",
            "가능합니다", "가능할까요", "어렵습니다", "필요합니다", "필요하시면", "궁금합니다", "그렇습니다",
            "맞습니다", "있습니다", "없습니다", "했습니다", "합니다", "하겠습니다", "되었습니다", "됐습니다",
            "드리겠습니다", "드렸습니다", "주시겠어요", "주시기바랍니다", "바랍니다", "하시겠습니까", "계십니까",
            "계셨습니다", "오셨습니다", "가셨습니다", "주셔서", "주시면", "해주세요", "해주시면", "해주셔서",
            "있으시면", "없으시면", "하시면", "되시면", "그러면", "그래서", "그런데", "그리고", "하지만", "그러나",
            "그렇지만", "따라서", "때문에", "덕분에", "혹시", "아마도", "반드시", "가능하면", "어떻게", "왜냐하면",
            "며칠", "오랜만에", "웬만하면", "금세", "굳이", "일일이", "깨끗이", "곰곰이", "틈틈이", "솔직히", "꼼꼼히",
            // 시간·일정
            "오늘", "내일", "모레", "어제", "그저께", "이번주", "다음주", "지난주", "이번달", "다음달", "지난달",
            "오전", "오후", "점심시간", "퇴근", "출근", "회의", "회의실", "일정", "약속", "미팅", "출장", "휴가", "연차",
            "반차", "외근", "야근", "주간", "야간", "월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일",
            // 업무 낱말
            "보고서", "자료", "서류", "문서", "파일", "메일", "이메일", "문자", "전화", "팩스", "결재", "결제", "승인",
            "담당자", "책임자", "관리자", "부서", "팀장님", "과장님", "부장님", "실장님", "원장님", "선생님", "교수님",
            "고객님", "환자분", "보호자", "직원", "동료", "업무", "내용", "사항", "관련", "검토", "확인", "진행", "처리",
            "완료", "보고", "공지", "안내", "문의", "요청", "답변", "회신", "연락", "전달", "공유", "수정", "변경",
            "취소", "예약", "접수", "발송", "제출", "등록", "신청", "신청서", "계약", "계약서", "견적", "견적서",
            "영수증", "청구서", "세금계산서", "비용", "금액", "입금", "송금", "통장", "계좌", "주소", "번호",
            "전화번호", "연락처", "이름", "성함", "생년월일", "주민등록번호", "비밀번호", "아이디",
            // 생활
            "사랑해", "보고싶어", "고마워", "미안해", "괜찮아", "알았어", "그래요", "좋아요", "좋습니다", "어디야",
            "뭐해", "언제", "어디", "누구", "무엇", "얼마", "얼마나", "도착했어", "출발했어", "기다려", "기다릴게",
            "갈게요", "할게요", "줄게요", "볼게요", "올게요", "먹을게요", "할게", "갈게", "줄게", "볼게",
            "배고파", "배고파요", "배고프다", "아파", "아파요", "바빠", "바빠요", "기뻐", "기뻐요", "슬퍼", "슬퍼요",
            "예뻐", "예뻐요", "나빠", "나빠요", "써요", "꺼요", "커요", "몰라", "몰라요", "달라", "달라요", "불러", "불러요",
            "들어", "들어요", "걸어", "걸어요", "추워", "추워요", "더워", "더워요", "어려워", "어려워요", "쉬워", "쉬워요",
            "무거워", "가벼워", "귀여워", "고마워", "고마워요", "반가워", "반가워요", "미안해", "미안해요", "뭐해", "뭐해요",
            "글자", "글씨", "오타", "맞춤법",
            // 영어
            "thank", "thanks", "please", "hello", "sorry", "meeting", "schedule", "tomorrow", "today", "yesterday",
            "morning", "afternoon", "evening", "because", "which", "their", "there", "where", "would", "could",
            "should", "about", "after", "before", "again", "always", "really", "receive", "separate", "until",
            "definitely", "business", "attached", "regards", "information", "available", "possible", "question",
            "answer", "check", "confirm", "confirmed", "update", "report", "document", "email", "phone", "number"
    ));
}
