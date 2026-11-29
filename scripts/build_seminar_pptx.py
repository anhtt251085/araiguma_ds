"""25分＋質疑15分。日本語。目的は捕獲結果の報告ではなく、DSの適用過程。"""

from __future__ import annotations

from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "docs" / "figures"
OUTFIG = ROOT / "outputs" / "figures"
OUT = ROOT / "docs" / "Ota_raccoon_encounter_process_25min.pptx"

NAVY = RGBColor(0x1F, 0x4E, 0x79)
TEAL = RGBColor(0x2E, 0x7D, 0x74)
GOLD = RGBColor(0xC4, 0xA3, 0x5A)
RUST = RGBColor(0xB8, 0x5C, 0x38)
INK = RGBColor(0x1A, 0x1A, 0x1A)
GRAY = RGBColor(0x5C, 0x65, 0x70)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
PALE = RGBColor(0xE8, 0xEE, 0xF4)
CREAM = RGBColor(0xF7, 0xF4, 0xEE)
SOFT = RGBColor(0xF4, 0xF7, 0xF8)
LINE = RGBColor(0xD5, 0xDE, 0xE6)
WARM = RGBColor(0xFA, 0xF2, 0xEA)
MINT = RGBColor(0xF4, 0xFB, 0xF9)

FONT = "Yu Gothic"
W = Inches(13.333)
H = Inches(7.5)


def _set_run_font(run, name, size_pt, bold, color, italic=False):
    run.font.size = Pt(size_pt)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    run.font.name = name
    rPr = run._r.get_or_add_rPr()
    for tag, face in (("a:latin", name), ("a:ea", FONT), ("a:cs", name)):
        el = rPr.find(qn(tag))
        if el is None:
            el = etree.SubElement(rPr, qn(tag))
        el.set("typeface", face)


def _tf(shape, margin=0.08):
    tf = shape.text_frame
    tf.word_wrap = True
    try:
        tf.margin_left = Inches(margin)
        tf.margin_right = Inches(margin)
        tf.margin_top = Inches(0.06)
        tf.margin_bottom = Inches(0.04)
    except Exception:
        pass
    return tf


def add_text(shape, lines, *, size=18, bold=False, color=INK, align=PP_ALIGN.LEFT, italic=False, space_after=6):
    tf = _tf(shape)
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space_after)
        run = p.add_run()
        run.text = line
        _set_run_font(run, FONT, size, bold, color, italic)
    return tf


def rect(slide, l, t, w, h, fill, line=None):
    s = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, l, t, w, h)
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(1.0)
    s.shadow.inherit = False
    return s


def round_rect(slide, l, t, w, h, fill, line=None):
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, l, t, w, h)
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    s.adjustments[0] = 0.08
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(1.15)
    s.shadow.inherit = False
    return s


def footer(slide, n, total, label="太田市アライグマ  ·  データサイエンスの適用"):
    rect(slide, Inches(0), Inches(7.28), W, Inches(0.22), NAVY)
    box = slide.shapes.add_textbox(Inches(0.4), Inches(7.28), Inches(10.5), Inches(0.22))
    add_text(box, [label], size=10, color=WHITE)
    num = slide.shapes.add_textbox(Inches(11.4), Inches(7.28), Inches(1.6), Inches(0.22))
    add_text(num, [f"{n}  /  {total}"], size=10, color=WHITE, align=PP_ALIGN.RIGHT)


def header_bar(slide, kicker, title, minutes=None):
    rect(slide, Inches(0), Inches(0), W, Inches(0.08), GOLD)
    rect(slide, Inches(0), Inches(0.08), W, Inches(1.18), NAVY)
    k = slide.shapes.add_textbox(Inches(0.45), Inches(0.16), Inches(10.5), Inches(0.28))
    add_text(k, [kicker], size=12, bold=True, color=GOLD)
    t = slide.shapes.add_textbox(Inches(0.45), Inches(0.42), Inches(10.8), Inches(0.7))
    add_text(t, [title], size=22, bold=True, color=WHITE)
    if minutes:
        round_rect(slide, Inches(11.25), Inches(0.38), Inches(1.7), Inches(0.5), GOLD)
        tb = slide.shapes.add_textbox(Inches(11.25), Inches(0.44), Inches(1.7), Inches(0.4))
        add_text(tb, [minutes], size=12, bold=True, color=NAVY, align=PP_ALIGN.CENTER)


def set_cell(cell, text, *, size=11, bold=False, color=INK, fill=WHITE, align=PP_ALIGN.CENTER):
    cell.text = str(text)
    cell.fill.solid()
    cell.fill.fore_color.rgb = fill
    tf = cell.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.runs[0] if p.runs else p.add_run()
    run.text = str(text)
    _set_run_font(run, FONT, size, bold, color)


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text.strip() + "\n"


def picture(slide, path, l, t, w, h):
    return slide.shapes.add_picture(str(path), l, t, w, h)


def blank(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


def build():
    prs = Presentation()
    prs.slide_width = W
    prs.slide_height = H
    slides = []

    def S():
        s = blank(prs)
        slides.append(s)
        return s

    # 1 表紙
    s = S()
    rect(s, Inches(0), Inches(0), W, H, NAVY)
    rect(s, Inches(0), Inches(0), Inches(0.18), H, GOLD)
    rect(s, Inches(0), Inches(6.85), W, Inches(0.65), RGBColor(0x16, 0x3A, 0x5C))
    k = s.shapes.add_textbox(Inches(0.7), Inches(1.05), Inches(11.8), Inches(0.4))
    add_text(k, ["研究発表  ·  発表25分 ＋ 質疑15分"], size=14, bold=True, color=GOLD)
    t = s.shapes.add_textbox(Inches(0.7), Inches(1.55), Inches(12.0), Inches(2.0))
    add_text(
        t,
        ["太田市アライグマ捕獲台帳への", "データサイエンスの適用"],
        size=30,
        bold=True,
        color=WHITE,
        space_after=6,
    )
    sub = s.shapes.add_textbox(Inches(0.7), Inches(3.7), Inches(11.8), Inches(1.3))
    add_text(
        sub,
        [
            "分析 → 前処理 → 特徴量 → モデル → 洞察 → 提案 → 意思決定支援",
            "捕獲件数の報告が目的ではない。疎な行政データに、どうDSを適用したかを示す。",
        ],
        size=16,
        color=PALE,
        space_after=8,
    )
    meta = s.shapes.add_textbox(Inches(0.7), Inches(5.2), Inches(11.5), Inches(1.2))
    add_text(
        meta,
        [
            "群馬県太田市  ·  特定外来生物アライグマ  ·  2022–2025年度 Excel台帳（842→807件）",
            "成功捕獲のみ  ·  罠夜数なし  ·  空振りなし  ·  多くは住所のみ",
        ],
        size=15,
        color=GOLD,
        space_after=6,
    )
    foot = s.shapes.add_textbox(Inches(0.7), Inches(6.95), Inches(12), Inches(0.4))
    add_text(foot, ["出力は「何頭捕れたか」ではなく、読み方・提案・システムである"], size=14, color=WHITE)
    notes(
        s,
        "発表は25分、あとで質疑が15分です。題目は、太田市のアライグマ捕獲台帳へのデータサイエンスの適用です。"
        "件数のグラフを見せに来たのではありません。\n\n"
        "金色の二行がデータの条件です。群馬県太田市、特定外来生物アライグマ、2022年から2025年度のExcel台帳。"
        "842件を重複除去して807件。成功捕獲のみ、罠夜数なし、空振りなし、多くは住所だけです。"
        "この疎な行政データを生態調査のように読むと、夜行性だ、個体数が増えた、成功率が何パーセントだ、と誤って主張してしまいます。\n\n"
        "矢印が今日の順です。分析、前処理、特徴量、モデル、洞察、提案、意思決定支援。"
        "一番下の一文が先取りです。出力は「何頭捕れたか」ではなく、読み方、提案、システムです。",
    )

    # 2 対象
    s = S()
    header_bar(s, "本発表の対象", "捕獲結果を語ることではない。データサイエンスの適用過程である", "0–2分")
    round_rect(s, Inches(0.4), Inches(1.5), Inches(6.15), Inches(5.45), WARM, RUST)
    ht = s.shapes.add_textbox(Inches(0.65), Inches(1.7), Inches(5.7), Inches(0.45))
    add_text(ht, ["今日やらないこと"], size=18, bold=True, color=RUST)
    ib = s.shapes.add_textbox(Inches(0.7), Inches(2.3), Inches(5.55), Inches(4.3))
    add_text(
        ib,
        [
            "•  年次の捕獲頭数を成果として並べる",
            "•  「夜行性74%」などの生態ストーリー",
            "•  個体数Nや檻あたり成功率の推定",
            "•  モデルのAUC競争や15項目チェックリスト",
            "•  ソフトウェア画面の操作説明を主にする",
        ],
        size=16,
        color=INK,
        space_after=12,
    )
    round_rect(s, Inches(6.75), Inches(1.5), Inches(6.15), Inches(5.45), MINT, TEAL)
    rt = s.shapes.add_textbox(Inches(7.0), Inches(1.7), Inches(5.7), Inches(0.45))
    add_text(rt, ["今日やること"], size=18, bold=True, color=TEAL)
    rb = s.shapes.add_textbox(Inches(7.05), Inches(2.3), Inches(5.55), Inches(4.3))
    add_text(
        rb,
        [
            "•  現場の問いをデータで解ける形にする",
            "•  分析 → 処理 → 特徴量 → モデルの連鎖",
            "•  洞察を読み、誤読を止める",
            "•  配置・点検の提案を検証可能な形にする",
            "•  意思決定支援として何を画面に出すか",
        ],
        size=16,
        color=INK,
        space_after=12,
    )
    notes(
        s,
        "タイトルの通り、捕獲結果を語ることではありません。データサイエンスの適用過程です。"
        "左が今日やらないこと、右がやることです。件数や生態の話で評価されると、適用が見えなくなるので、先に切ります。\n\n"
        "左を上から。年次の捕獲頭数を成果として並べません。"
        "夜行性74パーセントといった生態ストーリーも言いません。"
        "個体数Nや檻あたり成功率の推定もしません。このデータでは識別できません。"
        "モデルのAUC競争や15項目のチェックリストも、今日の主ではありません。"
        "ソフトウェア画面の操作説明を主にもしません。\n\n"
        "右です。現場の問いを、このデータで解ける形にします。"
        "分析、処理、特徴量、モデルの連鎖を通します。洞察を読んで誤読を止めます。"
        "配置と点検の提案は、検証できる形にします。"
        "最後に、意思決定支援として何を画面に出すかを決めます。"
        "以降のスライドは、この右側です。",
    )

    # 3 現場の問い
    s = S()
    header_bar(s, "解きたい問題", "市の防除業務に、データから何を返せるか", "2–3分")
    qs = [
        ("いつ点検するか", "件数の曜日・時刻は、アライグマの活動か、職員の勤務か。"),
        ("どこに檻を置くか", "農地縁・水路近傍の集中は、選択か、単にそこに置いただけか。"),
        ("昨年の地図を使ってよいか", "過去の核密度に置く規則は、翌年の捕獲を乱数よりよく覆うか。"),
        ("件数増をどう読むか", "96→243件は個体増か、努力量（檻・点検）の増加か。"),
    ]
    for i, (h, b) in enumerate(qs):
        col, row = i % 2, i // 2
        l = Inches(0.4 + col * 6.45)
        t = Inches(1.45 + row * 2.7)
        round_rect(s, l, t, Inches(6.25), Inches(2.5), WHITE, LINE)
        nbox = round_rect(s, l + Inches(0.22), t + Inches(0.28), Inches(0.55), Inches(0.55), NAVY)
        nt = s.shapes.add_textbox(l + Inches(0.22), t + Inches(0.35), Inches(0.55), Inches(0.42))
        add_text(nt, [str(i + 1)], size=16, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
        ht = s.shapes.add_textbox(l + Inches(0.95), t + Inches(0.32), Inches(5.0), Inches(0.5))
        add_text(ht, [h], size=18, bold=True, color=NAVY)
        bb = s.shapes.add_textbox(l + Inches(0.3), t + Inches(1.05), Inches(5.7), Inches(1.15))
        add_text(bb, [b], size=15, color=INK)
    notes(
        s,
        "市の防除業務に、データから何を返せるか。頭数ではありません。画面の四つが、この台帳で識別できる問いに翻訳したものです。\n\n"
        "1、いつ点検するか。件数の曜日と時刻は、アライグマの活動か、職員の勤務か。"
        "後で見る土日ゼロと10時ピークが、ここに効きます。\n\n"
        "2、どこに檻を置くか。農地縁や水路のそばに点が集まるのは、動物が選んだのか、単にそこに置いただけか。\n\n"
        "3、昨年の地図を使ってよいか。過去の核密度に置く規則は、翌年の捕獲を乱数よりよく覆うか。"
        "後の25地点の検証が、この問いに答えます。\n\n"
        "4、件数増をどう読むか。96件から243件は個体増か、檻と点検という努力量の増加か。"
        "四つ目は、この台帳では分離できない、と先に置きます。\n\n"
        "件数そのものは問いではありません。この四つが、あとでシステムが返す仕様です。",
    )

    # 4 疎さ
    s = S()
    header_bar(s, "データが難しい理由", "疎さ＝点の少なさではない。観測過程が欠けている", "3–5分")
    kinds = [
        ("観測", "成功捕獲だけ", "空振りが無い。不在が記録されない。存在のみ。"),
        ("時間", "1457日中972日がゼロ", "土日は構造的ゼロ。ゼロを落とすと勤務が見えない。"),
        ("空間", "多くは住所、GPSが無い", "10%はジオコード失敗。町丁目重心に潰れる点がある。"),
        ("努力量", "罠夜数が無い", "設置・点検・撤去が無い。件数増を個体増と分離できない。"),
    ]
    for i, (h, n, b) in enumerate(kinds):
        col, row = i % 2, i // 2
        l = Inches(0.4 + col * 6.45)
        t = Inches(1.45 + row * 2.7)
        round_rect(s, l, t, Inches(6.25), Inches(2.5), WHITE, LINE)
        badge = round_rect(s, l + Inches(0.2), t + Inches(0.22), Inches(1.35), Inches(0.42), NAVY if row == 0 else TEAL)
        bt = s.shapes.add_textbox(l + Inches(0.2), t + Inches(0.26), Inches(1.35), Inches(0.36))
        add_text(bt, [h], size=13, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
        nt = s.shapes.add_textbox(l + Inches(1.7), t + Inches(0.22), Inches(4.2), Inches(0.42))
        add_text(nt, [n], size=14, bold=True, color=RUST)
        bb = s.shapes.add_textbox(l + Inches(0.25), t + Inches(0.85), Inches(5.75), Inches(1.4))
        add_text(bb, [b], size=15, color=INK)
    notes(
        s,
        "タイトルを先に読みます。疎さは点の少なさではありません。観測過程が欠けています。"
        "ここに普通の予測や分類を置くと、個体数Nや檻あたり成功率を誤って出してしまいます。四枚をゆっくり。\n\n"
        "左上、観測。成功捕獲だけです。空振りが無く、不在が記録されません。存在のみです。\n\n"
        "右上、時間。1457日のうち972日がゼロです。土日は構造的ゼロです。ゼロを落とすと、勤務カレンダーが見えなくなります。\n\n"
        "左下、空間。多くは住所で、GPSがありません。10パーセントはジオコードに失敗します。町丁目の重心に潰れる点もあります。\n\n"
        "右下、努力量。罠夜数がありません。設置、点検、撤去の記録が無いので、件数増を個体増と分離できません。\n\n"
        "この四層があるので、個体数Nと檻あたり成功率は、最初から推定しません。",
    )

    # 5 パイプライン
    s = S()
    header_bar(s, "適用の骨格", "各段の出力が次段の入力。未来情報は履歴特徴に入れない", "5–6分")
    picture(s, FIG / "fig_pipeline.png", Inches(0.35), Inches(1.4), Inches(12.6), Inches(2.7))
    stages = [
        ("1 分析", "帳票のゆらぎ、土日ゼロ、10時ピークを先に見る。"),
        ("2 処理", "統合・品質・欠測・ジオコード。市役所では埋めない。"),
        ("3 特徴量", "時間・景観バッファ・履歴は1日シフト。適性スコアはXに入れない。"),
        ("4 モデル", "推定対象を三つに限る。漏洩する分類は走らせない。"),
        ("5 洞察→提案", "読み替えた発見を、配置規則と画面KPIにする。"),
        ("6 システム", "日英DSS。出す数はブロックAUCと翌年カバレッジ。"),
    ]
    for i, (h, b) in enumerate(stages):
        col, row = i % 3, i // 3
        l = Inches(0.4 + col * 4.25)
        t = Inches(4.25 + row * 1.4)
        round_rect(s, l, t, Inches(4.05), Inches(1.25), WHITE, LINE)
        ht = s.shapes.add_textbox(l + Inches(0.15), t + Inches(0.08), Inches(3.75), Inches(0.32))
        add_text(ht, [h], size=14, bold=True, color=NAVY)
        bb = s.shapes.add_textbox(l + Inches(0.15), t + Inches(0.42), Inches(3.75), Inches(0.72))
        add_text(bb, [b], size=12, color=INK)
    notes(
        s,
        "適用の骨格です。上の図と下の六枚は、少し役割が違います。\n\n"
        "上は処理の連鎖です。統合、品質管理、欠測補完、空間化、特徴量、モデル、評価。"
        "キャプションの通り、各段の出力が次段の入力です。未来情報は履歴特徴に入れません。"
        "段を飛ばすと、未来参照や、「ファイルがあるから主張できた」が起きます。\n\n"
        "下が今日の話の六段です。1分析。帳票のゆらぎ、土日ゼロ、10時ピークを先に見る。"
        "2処理。統合、品質、欠測、ジオコード。市役所では埋めない。"
        "3特徴量。時間、景観バッファ、履歴は1日シフト。適性スコアはXに入れない。"
        "4モデル。推定対象を三つに限る。漏洩する分類は走らせない。"
        "5洞察から提案。読み替えた発見を、配置規則と画面のKPIにする。"
        "6システム。日英のDSS。出す数はブロックAUCと翌年カバレッジです。\n\n"
        "ここから一段ずつ行きます。",
    )

    # 6 分析
    s = S()
    header_bar(s, "1. データ分析", "最初に見るのは分布と欠測の構造。モデルの前に誤読を止める", "6–9分")
    picture(s, FIG / "fig_weekday.png", Inches(0.25), Inches(1.38), Inches(6.35), Inches(3.85))
    picture(s, FIG / "fig_hour.png", Inches(6.7), Inches(1.38), Inches(6.25), Inches(3.85))
    cap = round_rect(s, Inches(0.4), Inches(5.35), Inches(12.5), Inches(1.65), MINT, TEAL)
    ct = s.shapes.add_textbox(Inches(0.6), Inches(5.48), Inches(12.15), Inches(1.4))
    add_text(
        ct,
        [
            "洞察：土日平均 0.00、ピーク 10時。これは檻の確認・止め刺しであり、夜行性の証拠ではない。"
            "帳票は年で変わる（地区→メッシュ）。(unknown) は無作為欠測ではなく様式変更。"
            "分析段階の成果は「件数」ではなく、時刻と曜日を生態として使ってはいけない、という読みの確定である。",
        ],
        size=14,
        color=INK,
        space_after=4,
    )
    notes(
        s,
        "一段目、データ分析です。最初に見るのは分布と欠測の構造です。モデルの前に誤読を止めます。"
        "止めないと、夜行性や成功率の話に進んでしまいます。左が曜日、右が時刻です。\n\n"
        "左。縦軸は、ゼロの日を含めた1日あたり平均捕獲件数です。月曜が約1.2件で一番高い。"
        "火から金は0.6前後。土と日は棒がありません。平均0.00です。"
        "アライグマが週末だけ休むのではなく、職員が点検しない日です。\n\n"
        "右。記録時刻です。0時から7時はほぼ空。8時もほとんど無い。"
        "9時と10時が突出し、10時がピークで約270件。11時も残る。午後は少なく、夜はほぼゼロです。"
        "これは檻の確認と止め刺しの時刻であって、夜行性の証拠ではありません。"
        "文献の夜行性と矛盾する必要はありません。ただ、この記録時刻では夜行性は言えません。\n\n"
        "下の緑の枠が、この段の成果です。帳票は年で変わり、地区がメッシュになります。"
        "unknownは無作為欠測ではなく、様式変更です。"
        "分析の成果は件数ではなく、時刻と曜日を生態として使ってはいけない、という読みが確定したことです。",
    )

    # 7 処理
    s = S()
    header_bar(s, "2. データ処理", "汚いExcelを、分析可能な表にする。欠測は発明しない", "9–12分")
    picture(s, FIG / "fig_geocode_flow.png", Inches(0.3), Inches(1.38), Inches(12.7), Inches(2.55))
    steps = [
        ("統合", "「アライグマ」シート、ヘッダゆらぎ、和暦→西暦、年次を縦結合。842→重複除去807。"),
        ("品質", "体長20–120 cm、体重0.5–25 kgの外は欠測化。性別を正規化。重複キーで落とす。"),
        ("欠測", "地区は町丁辞書で補完し、補完フラグを残す。生体は性×地区の中央値。文字列の「nan」は作らない。"),
        ("空間化", "住所＋市＋県＋Japan でジオコード。失敗は空。市役所座標で埋めない。測地→平面メートル。"),
    ]
    for i, (h, b) in enumerate(steps):
        col, row = i % 2, i // 2
        l = Inches(0.4 + col * 6.45)
        t = Inches(4.1 + row * 1.45)
        round_rect(s, l, t, Inches(6.25), Inches(1.32), WHITE, LINE)
        ht = s.shapes.add_textbox(l + Inches(0.18), t + Inches(0.1), Inches(5.9), Inches(0.32))
        add_text(ht, [h], size=14, bold=True, color=TEAL)
        bb = s.shapes.add_textbox(l + Inches(0.18), t + Inches(0.45), Inches(5.9), Inches(0.75))
        add_text(bb, [b], size=13, color=INK)
    notes(
        s,
        "二段目、データ処理です。汚いExcelを分析可能な表にする。欠測は発明しません。"
        "年次で帳票が違い、住所は座標ではない。ここで雑に埋めると、地図も距離も嘘になります。"
        "上が空間化の流れ、下が四作業です。\n\n"
        "上の図を左から。台帳の住所には測位がありません。検索文に市、県、国を付け、ジオコーダを主から補助へ通し、"
        "緯度経度と精度クラスを得て、メートルの投影座標にします。"
        "オレンジ。失敗は欠測のまま残す。市役所座標では埋めません。"
        "緑。成功点だけ地図、距離、生息地へ。807件中728件、90.2パーセントです。\n\n"
        "下の四枚。統合。アライグマのシート、ヘッダゆらぎ、和暦を西暦、年次を縦結合。842から重複除去807。"
        "品質。体長20から120センチ、体重0.5から25キロの外は欠測化。性別を正規化。重複キーで落とす。"
        "欠測。地区は町丁辞書で補完し、補完フラグを残す。生体は性かける地区の中央値。文字列のnanは作りません。"
        "空間化。住所、市、県、Japan。失敗は空。測地から平面メートル。\n\n"
        "この段の原則は、欠測を発明しない、です。728点が、後の地図の入力になります。",
    )

    # 8 特徴量
    s = S()
    header_bar(s, "3. 特徴量工学", "使える変数を足し、使ってはいけない変数を足さない", "12–14分")
    feats = [
        ("時間", "年・月・季節・曜日・日本の休日、朝昼夜ビン。全市の7/30/90日移動。地区履歴は1日シフトしてから平均（未来参照しない）。"),
        ("生物", "BCI、log体重の残差。年齢階級は体長の代理なので、分類の目的変数にしない。"),
        ("景観", "水路・農地・森林までの距離。500 mバッファの面積率・エッジ・多様度。点NDVIよりバッファを優先（重心化対策）。"),
        ("二次データ", "気象、日の出日没（Asia/Tokyo固定）、OSM、Sentinel-2 NDVI、標高。投影は平面直角VII系。"),
        ("入れない", "ヒューリスティック適性スコアはRSFのXから除外（構成要素と共線、符号が反転する）。"),
        ("監査", "体重予測から log(体重) やBCIを落とす。性別AUC=1の分類は走らせない。"),
    ]
    for i, (h, b) in enumerate(feats):
        col, row = i % 2, i // 2
        l = Inches(0.4 + col * 6.45)
        t = Inches(1.42 + row * 1.85)
        round_rect(s, l, t, Inches(6.25), Inches(1.7), WHITE, LINE)
        ht = s.shapes.add_textbox(l + Inches(0.2), t + Inches(0.15), Inches(5.85), Inches(0.38))
        add_text(ht, [h], size=16, bold=True, color=NAVY)
        bb = s.shapes.add_textbox(l + Inches(0.2), t + Inches(0.55), Inches(5.85), Inches(1.0))
        add_text(bb, [b], size=13, color=INK)
    notes(
        s,
        "三段目、特徴量工学です。使える変数を足し、使ってはいけない変数を足さない。"
        "適性スコアを入れるとAUCが1に近くなり、予測できたように見えます。六枚を左上から。\n\n"
        "時間。年、月、季節、曜日、日本の休日、朝昼夜のビン。全市の7日、30日、90日の移動。"
        "地区履歴は1日シフトしてから平均します。未来参照しません。\n\n"
        "生物。BCIと、対数体重の残差は作ります。ただし年齢階級は体長の代理なので、分類の目的変数にはしません。"
        "BCIを作ることと、体重予測のXにBCIを入れることは別です。後者は右下の監査で落とします。\n\n"
        "景観。水路、農地、森林までの距離。500メートルバッファの面積率、エッジ、多様度。"
        "点が町丁目重心に潰れるので、点のNDVIよりバッファを優先します。\n\n"
        "二次データ。気象、日の出日没は東京時間に固定、OSM、Sentinel-2のNDVI、標高。投影は平面直角VII系です。\n\n"
        "入れない。ヒューリスティックの適性スコアは、RSFのXから外します。距離など構成要素と共線で、符号が反転します。\n\n"
        "監査。体重予測から対数体重やBCIを落とす。性別でAUCが1になる分類は走らせない。\n\n"
        "この段の成果は精度ではなく、漏洩する列を次へ渡さないことです。",
    )

    # 9 モデル設計
    s = S()
    header_bar(s, "4. モデル設計", "疎さのまま解ける問いだけを残す。Nは推定しない", "14–16分")
    picture(s, FIG / "fig_concept.png", Inches(0.4), Inches(1.38), Inches(12.5), Inches(2.45))
    eq = round_rect(s, Inches(0.4), Inches(3.95), Inches(12.5), Inches(0.65), NAVY)
    et = s.shapes.add_textbox(Inches(0.5), Inches(4.05), Inches(12.3), Inches(0.48))
    add_text(
        et,
        ["観測強度 λ(s,t) = 生息地(s) × 季節性(t) × 努力量(t)     ※ 個体数でも罠成功率でもない"],
        size=15,
        bold=True,
        color=WHITE,
        align=PP_ALIGN.CENTER,
    )
    mods = [
        ("点検の強度", "全日（ゼロ込み）のポアソンGLM。曜日＝勤務、月＝季節。"),
        ("置き場所の選択", "独立背景のRSF。検証は2 kmブロック。ランダム分割は参考。"),
        ("配置規則", "履歴KDE＋格子＋生息地の合成。評価は翌年ホールドアウト。"),
    ]
    for i, (h, b) in enumerate(mods):
        l = Inches(0.4 + i * 4.25)
        round_rect(s, l, Inches(4.8), Inches(4.05), Inches(2.15), WHITE, LINE)
        ht = s.shapes.add_textbox(l + Inches(0.15), Inches(4.95), Inches(3.75), Inches(0.4))
        add_text(ht, [h], size=15, bold=True, color=TEAL)
        bb = s.shapes.add_textbox(l + Inches(0.15), Inches(5.4), Inches(3.75), Inches(1.35))
        add_text(bb, [b], size=14, color=INK)
    notes(
        s,
        "四段目、モデル設計です。疎さのまま解ける問いだけを残す。個体数Nは推定しません。"
        "疎いまま頭数や檻の成功率を回帰すると、識別できない量を数字にしてしまいます。\n\n"
        "上の図の題。捕獲は個体数そのものではなく、遭遇強度として観測されます。"
        "左が生息地の適性、かける季節性フェノロジー、さらにかける努力量、点検カレンダーです。"
        "下の式。観測強度λは遭遇過程、存在かける発見です。\n\n"
        "紺の帯が同じ式を、発表用に書き直したものです。"
        "λは生息地かける季節性かける努力量。注記の通り、個体数でも罠成功率でもありません。\n\n"
        "下の三つが、置いたモデルです。点検の強度。全日、ゼロ込みのポアソンGLM。曜日が勤務、月が季節。"
        "置き場所の選択。独立背景のRSF。検証は2キロブロック。ランダム分割は参考。"
        "配置規則。履歴の核密度、格子、生息地の合成。評価は翌年ホールドアウト。\n\n"
        "解けるのは点検カレンダー、相対的なホットスポット、翌年の検証です。三本ともNは出していません。",
    )

    # 10 洞察
    s = S()
    header_bar(s, "5. 洞察", "モデルは、先の分析を定量で裏付けるために使う", "16–19分")
    picture(s, FIG / "fig_month_irr.png", Inches(0.25), Inches(1.38), Inches(6.3), Inches(3.35))
    picture(s, FIG / "fig_rsf_auc.png", Inches(6.65), Inches(1.38), Inches(6.3), Inches(3.35))
    boxes = [
        (TEAL, "点検", "土日βは完全分離。7月は1月の約4倍（曜日調整後）。気温の生相関0.20は月を入れると残差0.08。"),
        (NAVY, "場所", "主結果はブロックGLM AUC 0.64。農地・水路に近いほど存在。RF 0.97は背景コピー＋ランダム分割の警告。"),
        (RUST, "予測", "1 km格子は持続（先月コピー）が勝つ。全市Prophetは前年同月ナイーブに負ける（MAE 9.2対6.2）。"),
    ]
    for i, (c, h, b) in enumerate(boxes):
        l = Inches(0.4 + i * 4.25)
        round_rect(s, l, Inches(4.85), Inches(4.05), Inches(2.15), WHITE, c)
        ht = s.shapes.add_textbox(l + Inches(0.15), Inches(4.98), Inches(3.75), Inches(0.32))
        add_text(ht, [h], size=14, bold=True, color=c)
        bb = s.shapes.add_textbox(l + Inches(0.15), Inches(5.35), Inches(3.75), Inches(1.45))
        add_text(bb, [b], size=13, color=INK)
    notes(
        s,
        "五段目、洞察です。モデルは、先の分析を定量で裏付けるために使います。"
        "勤務カレンダーだ、ホットスポットだ、を感覚で止めず、数字で固定します。固定しないと提案が根拠を失います。"
        "上が二つの図、下が三枚のカードです。\n\n"
        "左の図。1月を1とした発生率比で、曜日を調整した残差季節性です。"
        "7月が約4で、誤差棒も1より上。6月と10月も高い。12月は1に戻ります。"
        "下の点検カード。土日のβは完全分離。7月は1月の約4倍、曜日調整後です。"
        "気温の生相関0.20は、月を入れると残差0.08です。季節であって、気温そのものではありません。\n\n"
        "右の図。ROC-AUCです。左から、GLMの空間ブロック0.64。これが主結果です。"
        "GLMのランダム分割0.68、ランダム森林の空間ブロック0.68。右端だけ、ランダム森林のランダム分割が0.97です。"
        "場所カードの通り、0.97は背景コピーとランダム分割の警告で、成果ではありません。"
        "農地と水路に近いほど存在します。\n\n"
        "下段右、予測カード。1キロ格子は持続、先月コピーが勝つ。"
        "全市Prophetは前年同月ナイーブに負けます。MAE 9.2対6.2。"
        "AUC競争の話にはしません。これが次の提案の入力です。",
    )

    # 主要結果
    s = S()
    header_bar(s, "主要結果  ·  データサイエンスが返したもの", "件数の羅列ではなく、読みと提案に使う数", "17–19分")
    kpis = [
        (TEAL, "807件", "842→重複除去。成功捕獲のみ。これが入力。"),
        (NAVY, "728座標", "ジオコード90%。失敗79件は空。地図の点になる。"),
        (TEAL, "土日 0.00 / 10時", "点検カレンダーの根拠。夜行性としては使わない。"),
        (NAVY, "RSF AUC 0.64", "2 kmブロックGLM。農地・水路が負（近いほど存在）。"),
        (GOLD, "推奨罠 25地点", "緯度経度＋巡回順。間隔500 m、水路15 m除外。"),
        (RUST, "翌年カバレッジ ≈17%", "乱数16.7%とほぼ同じ。昨年地図の固定は提案しない。"),
        (TEAL, "翌月 ナイーブ", "MAE 6.2。Prophet 9.2。DSSの件数は前年同月。"),
        (RUST, "N・成功率は出さない", "罠夜数も空振りも無い。推定不能と明示するのが結果。"),
    ]
    for i, (c, n, b) in enumerate(kpis):
        col, row = i % 4, i // 4
        l = Inches(0.35 + col * 3.22)
        t = Inches(1.45 + row * 2.75)
        round_rect(s, l, t, Inches(3.08), Inches(2.55), WHITE, c)
        nt = s.shapes.add_textbox(l + Inches(0.12), t + Inches(0.2), Inches(2.84), Inches(0.85))
        add_text(nt, [n], size=18, bold=True, color=c, align=PP_ALIGN.CENTER)
        bb = s.shapes.add_textbox(l + Inches(0.14), t + Inches(1.1), Inches(2.8), Inches(1.25))
        add_text(bb, [b], size=13, color=INK, align=PP_ALIGN.CENTER)
    notes(
        s,
        "主要結果です。件数の羅列ではなく、読みと提案に使う数です。"
        "八つのカードを、上段左から、下段左から、指しながら読みます。出した数と、出さない数を同じ面に置いています。\n\n"
        "807件。842から重複除去。成功捕獲のみ。これが入力です。"
        "728座標。ジオコード90パーセント。失敗79件は空。地図の点になります。"
        "土日0.00と10時。点検カレンダーの根拠です。夜行性としては使いません。"
        "RSF AUC 0.64。2キロブロックのGLM。農地と水路が負、近いほど存在します。\n\n"
        "下段。推奨罠25地点。緯度経度と巡回順。間隔500メートル、水路15メートル除外。"
        "翌年カバレッジおよそ17パーセント。乱数16.7パーセントとほぼ同じ。昨年地図の固定は提案しません。"
        "翌月はナイーブ。MAE 6.2、Prophetは9.2。DSSの件数は前年同月です。"
        "最後のカード。Nと成功率は出さない。罠夜数も空振りも無い。"
        "推定しなかった、ではなく、推定不能と明示するのが結果です。",
    )

    # 地図と座標
    s = S()
    header_bar(s, "システム出力  ·  地図と座標", "住所を測地座標にし、レイヤを重ねて意思決定の面にする", "19–21分")
    picture(s, FIG / "fig_map_layers.png", Inches(0.3), Inches(1.38), Inches(6.5), Inches(3.55))
    picture(s, FIG / "fig_capture_map.png", Inches(6.9), Inches(1.38), Inches(6.05), Inches(3.55))
    bits = [
        ("座標", "WGS84（緯度経度）→ EPSG:6677（メートル）。距離・間隔・水路15 mは平面で計算。"),
        ("品質", "検索文は住所＋太田市＋群馬県＋Japan。他都市ヒットを防ぐ。失敗は市役所で埋めない。"),
        ("地図", "背景→核密度→景観→捕獲点→推奨罠。DSSのヒートマップは同じ座標を読む。"),
    ]
    for i, (h, b) in enumerate(bits):
        l = Inches(0.4 + i * 4.25)
        round_rect(s, l, Inches(5.1), Inches(4.05), Inches(1.9), WHITE, LINE)
        ht = s.shapes.add_textbox(l + Inches(0.15), Inches(5.22), Inches(3.75), Inches(0.35))
        add_text(ht, [h], size=14, bold=True, color=NAVY)
        bb = s.shapes.add_textbox(l + Inches(0.15), Inches(5.58), Inches(3.75), Inches(1.25))
        add_text(bb, [b], size=13, color=INK)
    notes(
        s,
        "システム出力、地図と座標です。住所を測地座標にし、レイヤを重ねて意思決定の面にします。"
        "住所のままでは500メートル間隔も水路15メートルも測れません。\n\n"
        "左は地理の地図ではありません。レイヤの積み方です。下から、背景地図の道路と地名、"
        "核密度、景観の水路・森林・農地、捕獲マーカー、一番上が意思決定の推奨罠と予測格子です。"
        "下から積んで、上で決める。\n\n"
        "右が実際の点です。横が経度、縦が緯度。色は最寄り水路までの距離で、明るいほど水路に近い。"
        "右下の星が市役所の参照点です。失敗を埋めた点ではありません。点が農地縁と水路沿いに散っています。\n\n"
        "下の三枚。座標。WGS84の緯度経度からEPSG 6677のメートルへ。距離、間隔、水路15メートルは平面で計算。"
        "品質。検索文は住所、太田市、群馬県、Japan。他都市ヒットを防ぐ。失敗は市役所で埋めない。"
        "地図。背景、核密度、景観、捕獲点、推奨罠。DSSのヒートマップは同じ座標を読みます。\n\n"
        "可視化ではなく、距離を計算できる面にしたのが成果です。推奨の座標は次です。",
    )

    # 11 解決策の設計
    s = S()
    header_bar(s, "6. 解決策の設計", "洞察を、現場が実行できる規則に落とす", "20–21分")
    picture(s, FIG / "fig_trap_logic.png", Inches(0.35), Inches(1.38), Inches(12.6), Inches(3.15))
    cards = [
        ("候補", "捕れた場所の核密度上位200。予測格子の中心ではない。"),
        ("実行不能の除外", "水路中心から15 m未満を落とす（川の中に置かない）。"),
        ("点数と選択", "密度0.5＋近傍予測0.3＋生息地0.2。25点、間隔500 m、巡回は最近傍。"),
    ]
    for i, (h, b) in enumerate(cards):
        l = Inches(0.4 + i * 4.25)
        round_rect(s, l, Inches(4.7), Inches(4.05), Inches(2.3), WHITE, LINE)
        ht = s.shapes.add_textbox(l + Inches(0.18), Inches(4.85), Inches(3.7), Inches(0.35))
        add_text(ht, [h], size=15, bold=True, color=NAVY)
        bb = s.shapes.add_textbox(l + Inches(0.18), Inches(5.25), Inches(3.7), Inches(1.55))
        add_text(bb, [b], size=14, color=INK)
    notes(
        s,
        "六段目、解決策の設計です。洞察を、現場が実行できる規則に落とします。"
        "地図のまま終わらせません。上の題を先に。予測は罠座標そのものではない。候補を採点する一つの入力です。\n\n"
        "五つの箱を左から。1、候補。核密度の上位200点、捕獲の履歴です。予測格子の中心ではありません。"
        "2、実行不能を除外。水路中心から15メートル未満。川の中に置かない。"
        "3、点数。履歴0.5、予測0.3、生息地0.2。"
        "4、貪欲に25点。既に選んだ点から500メートル以上。"
        "5、巡回順。最近傍で回る。\n\n"
        "下が同じ手順を三枚にまとめたものです。候補、実行不能の除外、点数と選択。\n\n"
        "緑の枠が使い方です。翌月予測は、各候補の最近傍1キロセルを0から1に正規化して加重に入れる。"
        "1キロ格子の中心に檻は置かない。評価は「予測が高いか」ではなく、翌年の捕獲点を500メートルで覆えたかです。"
        "成功率の予測ではありません。次が、座標のついた25地点です。",
    )

    # 罠推奨
    s = S()
    header_bar(s, "システム出力  ·  罠の推奨", "25地点の緯度経度と巡回順。成功率ではない", "21–23分")
    picture(s, FIG / "fig_map_traps.png", Inches(0.25), Inches(1.38), Inches(6.35), Inches(3.55))
    trap_rows = [
        ["順", "ID", "緯度", "経度", "合成"],
        ["1", "1", "36.2501", "139.3419", "0.81"],
        ["2", "19", "36.2489", "139.3419", "0.79"],
        ["3", "20", "36.2489", "139.3402", "0.79"],
        ["4", "16", "36.2501", "139.3401", "0.80"],
        ["5", "18", "36.2513", "139.3401", "0.80"],
        ["6", "21", "36.2525", "139.3401", "0.78"],
        ["7", "22", "36.2525", "139.3419", "0.78"],
        ["8", "17", "36.2513", "139.3419", "0.80"],
    ]
    tbl = s.shapes.add_table(len(trap_rows), 5, Inches(6.7), Inches(1.38), Inches(6.2), Inches(3.55)).table
    widths = [Inches(0.7), Inches(0.7), Inches(1.55), Inches(1.7), Inches(1.15)]
    for j, w in enumerate(widths):
        tbl.columns[j].width = w
    for i, row in enumerate(trap_rows):
        for j, val in enumerate(row):
            set_cell(
                tbl.cell(i, j),
                val,
                size=11,
                bold=(i == 0),
                color=WHITE if i == 0 else INK,
                fill=NAVY if i == 0 else (PALE if i % 2 == 0 else WHITE),
            )
    cap = round_rect(s, Inches(0.4), Inches(5.05), Inches(12.5), Inches(1.95), WARM, GOLD)
    ct = s.shapes.add_textbox(Inches(0.6), Inches(5.18), Inches(12.15), Inches(1.7))
    add_text(
        ct,
        [
            "全25地点＋巡回経路をDSSとGeoJSONで返す。上表は巡回の先頭8点。水路15 m未満は除外済み。",
            "2025年ホールドアウト（半径500 m）：乱数16.7% · 時空間のみ17.2% · ブレンド15.3%。学習期内35%は凡例。",
            "これは「置く候補の座標」であり、檻あたり成功率でも個体数Nでもない。",
        ],
        size=14,
        color=INK,
        space_after=4,
    )
    notes(
        s,
        "システム出力、罠の推奨です。25地点の緯度経度と巡回順。成功率ではありません。"
        "現場が使えるのは格子の色ではなく、置く点です。\n\n"
        "左の地図。薄い点がジオコードした捕獲。オレンジの三角が推奨25地点です。"
        "南寄りに固まり、北と西にも散っています。青い点が年次の重心で、2022から2026へ南東に動いています。星は市役所です。\n\n"
        "右の表は巡回の先頭8点。列は順、ID、緯度、経度、合成。"
        "1番は北緯36.2501、東経139.3419、合成0.81。2番、3番と隣の点へ進みます。\n\n"
        "下の枠を読みます。全25地点と巡回経路をDSSとGeoJSONで返す。水路15メートル未満は除外済み。"
        "2025年ホールドアウト、半径500メートル。乱数16.7パーセント、時空間のみ17.2、ブレンド15.3。"
        "学習期内35パーセントは凡例で、主張しません。"
        "これは置く候補の座標であり、檻あたり成功率でも個体数Nでもありません。"
        "乱数並みでも座標は返します。昨年の地図を固定して使うな、というのが提案です。",
    )

    # システム：返す / 返さない
    s = S()
    header_bar(s, "システムが返すもの・返さないもの", "推定不能な量を画面に出さないことが、意思決定支援", "23–24分")
    round_rect(s, Inches(0.4), Inches(1.42), Inches(6.2), Inches(5.5), MINT, TEAL)
    ht = s.shapes.add_textbox(Inches(0.6), Inches(1.58), Inches(5.85), Inches(0.45))
    add_text(ht, ["返す（DSS・地図・表）"], size=18, bold=True, color=TEAL)
    rb = s.shapes.add_textbox(Inches(0.65), Inches(2.15), Inches(5.7), Inches(4.5))
    add_text(
        rb,
        [
            "•  捕獲点の地図（728座標）",
            "•  推奨罠25地点の緯度・経度・巡回順",
            "•  水路除外と500 m間隔の実行可能性",
            "•  翌月件数（前年同月ナイーブ）",
            "•  点検の読み：平日午前、夜勤は組まない",
            "•  KPI：ブロックAUC 0.64、翌年カバレッジ",
            "•  日英切替の現場画面",
        ],
        size=15,
        color=INK,
        space_after=8,
    )
    round_rect(s, Inches(6.8), Inches(1.42), Inches(6.1), Inches(5.5), WARM, RUST)
    ht2 = s.shapes.add_textbox(Inches(7.0), Inches(1.58), Inches(5.75), Inches(0.45))
    add_text(ht2, ["返さない（DSの結論）"], size=18, bold=True, color=RUST)
    rb2 = s.shapes.add_textbox(Inches(7.05), Inches(2.15), Inches(5.65), Inches(4.5))
    add_text(
        rb2,
        [
            "•  個体数 N（占有・N-mixtureはデータ不足）",
            "•  檻あたり成功率（空振りが無い）",
            "•  時刻からの夜行性",
            "•  RF AUC 0.97、学習期内覆い率35%",
            "•  負の件数を出す生Prophet",
            "",
            "設置・点検・空振りが1年分あれば、",
            "右の成功率モデルに上げられる。",
        ],
        size=15,
        color=INK,
        space_after=8,
    )
    notes(
        s,
        "システムが返すもの、返さないものです。推定不能な量を画面に出さないことが、意思決定支援です。"
        "出せない数を出すと、市がそれを科学の答えとして使います。左が返す、右が返さない。\n\n"
        "左を上から。捕獲点の地図、728座標。推奨罠25地点の緯度、経度、巡回順。"
        "水路除外と500メートル間隔の実行可能性。翌月件数は前年同月ナイーブ。"
        "点検の読みは平日午前、夜勤は組まない。KPIはブロックAUC 0.64と翌年カバレッジ。日英切替の現場画面です。\n\n"
        "右。個体数N。占有やN-mixtureはデータ不足です。檻あたり成功率。空振りが無い。"
        "時刻からの夜行性。RFのAUC 0.97と学習期内覆い率35パーセント。負の件数を出す生Prophet。\n\n"
        "右は「やらなかった」ではありません。このデータでは識別できない、というDSの結論です。"
        "一番下。設置、点検、空振りが1年分あれば、右の成功率モデルに上げられます。",
    )

    # 14 流れのまとめ
    s = S()
    header_bar(s, "持ち帰る流れ", "データサイエンスは、この順で問題を解いた", "24–25分")
    sents = [
        ("分析→処理", TEAL, "土日ゼロと10時を読み、住所を728座標にした。欠測は市役所で埋めない。"),
        ("洞察→地図", NAVY, "点検は平日午前。地図に捕獲点と推奨罠25地点（緯度経度・巡回）を載せる。"),
        ("出す／出さない", RUST, "Nと檻あたり成功率は推定不能と明示する。画面には検証済みの数だけ出す。"),
    ]
    for i, (h, c, text) in enumerate(sents):
        t = Inches(1.5 + i * 1.7)
        round_rect(s, Inches(0.5), t, Inches(2.3), Inches(1.4), c)
        bt = s.shapes.add_textbox(Inches(0.55), t + Inches(0.45), Inches(2.2), Inches(0.55))
        add_text(bt, [h], size=18, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
        round_rect(s, Inches(3.0), t, Inches(9.85), Inches(1.4), WHITE, c)
        tb = s.shapes.add_textbox(Inches(3.25), t + Inches(0.35), Inches(9.4), Inches(0.8))
        add_text(tb, [text], size=18, color=INK)
    notes(
        s,
        "持ち帰る流れです。データサイエンスは、この順で問題を解きました。"
        "25分のあと残してほしいのは件数ではなく、この三行です。捕獲頭数のまとめには戻りません。\n\n"
        "一行目、分析から処理。土日ゼロと10時を読み、住所を728座標にした。欠測は市役所で埋めない。\n\n"
        "二行目、洞察から地図。点検は平日午前。地図に捕獲点と推奨罠25地点、緯度経度と巡回を載せる。\n\n"
        "三行目、出す、出さない。Nと檻あたり成功率は推定不能と明示する。画面には検証済みの数だけ出す。\n\n"
        "この三文が、今日の適用過程の要約です。",
    )

    # 15 質疑
    s = S()
    rect(s, Inches(0), Inches(0), W, H, NAVY)
    rect(s, Inches(0), Inches(0), Inches(0.18), H, GOLD)
    t = s.shapes.add_textbox(Inches(0.8), Inches(1.9), Inches(11.5), Inches(1.1))
    add_text(t, ["質疑"], size=48, bold=True, color=WHITE)
    sub = s.shapes.add_textbox(Inches(0.8), Inches(3.25), Inches(11.5), Inches(1.6))
    add_text(
        sub,
        ["15分。予備：ジオコード、格子に見える理由、", "捨てた分類、想定問答。"],
        size=20,
        color=PALE,
        space_after=8,
    )
    ask = s.shapes.add_textbox(Inches(0.8), Inches(5.2), Inches(11.5), Inches(1.2))
    add_text(ask, ["次のDS段階に必要な入力：檻の設置日・点検日・空振りの1年分"], size=18, color=GOLD)
    notes(
        s,
        "ご質問をどうぞ。15分です。件数の話に戻されたら、パイプラインのどの段の話かを聞き返します。"
        "適用過程が見えなくなるからです。\n\n"
        "予備は四つです。ジオコード、格子に見える理由、捨てた分類、想定問答。"
        "金色の行が、次のDS段階に必要な入力です。檻の設置日、点検日、空振りの1年分。"
        "それがあれば、成功率の話に進めます。",
    )

    # 予備 ジオコード詳細
    s = S()
    header_bar(s, "予備  ·  処理の詳細", "検索文と、市役所で埋めない理由", None)
    picture(s, FIG / "fig_geocode_query.png", Inches(0.35), Inches(1.4), Inches(12.6), Inches(5.5))
    notes(
        s,
        "予備、処理の詳細です。検索文と、市役所で埋めない理由。GPSの精度は、という質問向けです。\n\n"
        "題。検索文の作り方。他都市への誤ヒットを防ぐ。四つの箱です。\n\n"
        "左上、記録。住所は○○町1-2-3、地区は沢野、のように入っています。"
        "右上、採用する検索文。1、住所、太田市、群馬県、Japan。2、住所に地区名も足す。"
        "左下、送らない。番地だけ、市名の無い町名だけ、他県の同名地名。「太田」だけでは飛びます。"
        "右下、返すもの。緯度経度は世界測地系。精度は屋上、補間、重心、概略。失敗なら空です。\n\n"
        "失敗を市役所で埋めると、距離も核密度も嘘になります。無い点がおよそ1割、一部は町丁目重心です。"
        "それが精度の上限です。座標は発明しません。",
    )

    # 予備 格子
    s = S()
    header_bar(s, "予備  ·  提案の見かけ", "予測が格子に見えるのは、配置規則ではない", None)
    round_rect(s, Inches(0.4), Inches(1.5), Inches(6.2), Inches(5.4), WHITE, LINE)
    lt = s.shapes.add_textbox(Inches(0.65), Inches(1.7), Inches(5.75), Inches(0.45))
    add_text(lt, ["見えているもの"], size=18, bold=True, color=NAVY)
    lb = s.shapes.add_textbox(Inches(0.65), Inches(2.3), Inches(5.75), Inches(4.3))
    add_text(
        lb,
        [
            "•  時空間層は1 km格子。ゼロセルを含む。",
            "•  背景の大半は同じ低い率。上位を描くと格子になる。",
            "•  持続RMSE 0.40 がポアソン 0.49 に勝つ。",
        ],
        size=16,
        color=INK,
        space_after=14,
    )
    round_rect(s, Inches(6.85), Inches(1.5), Inches(6.05), Inches(5.4), PALE, TEAL)
    rt = s.shapes.add_textbox(Inches(7.1), Inches(1.7), Inches(5.6), Inches(0.45))
    add_text(rt, ["システムの置き方"], size=18, bold=True, color=TEAL)
    rb = s.shapes.add_textbox(Inches(7.1), Inches(2.3), Inches(5.6), Inches(4.3))
    add_text(
        rb,
        [
            "•  候補は核密度の上位200（捕れた場所）。",
            "•  最近傍セルで採点。セル中心に檻は置かない。",
            "•  持続に勝てない層は「予測」と画面に書かない。",
        ],
        size=16,
        color=INK,
        space_after=14,
    )
    notes(
        s,
        "予備、提案の見かけです。予測が格子に見えるのは、配置規則ではありません。"
        "等間隔のホットスポットか、と聞かれたら、左と右を分けて返します。\n\n"
        "左、見えているもの。時空間層は1キロ格子で、ゼロセルを含む。"
        "背景の大半は同じ低い率なので、上位を描くと格子になります。"
        "持続のRMSE 0.40がポアソン0.49に勝ちます。これは描画です。\n\n"
        "右、システムの置き方。候補は核密度の上位200、捕れた場所です。"
        "最近傍セルで採点する。セルの中心に檻は置かない。"
        "持続に勝てない層は、「予測」と画面に書かない。\n\n"
        "格子は見かけ、檻は核密度の候補に置きます。",
    )

    # 予備 漏洩
    s = S()
    header_bar(s, "予備  ·  走らせないモデル", "特徴量工学の一部は、モデルを捨てること", None)
    rows = [
        ("性別・年齢 AUC=1", "ラベルが特徴量の関数。成果にしない。"),
        ("高リスク地区分類", "地区は群であり、年によって帳票欠落。"),
        ("体重〜log(体重)", "同義変換を回帰の前に落とす。"),
        ("適性スコアをXへ", "同じ距離から作る。符号が反転する。"),
        ("Gi* とKDEを二重の証拠に", "KDEは平滑強度。局所統計の再発見ではない。"),
        ("ファイルがある＝主張できる", "科学的カバレッジは品質判定。Prophetは診断のみ。"),
    ]
    for i, (h, b) in enumerate(rows):
        col, row = i % 2, i // 2
        l = Inches(0.4 + col * 6.45)
        t = Inches(1.45 + row * 1.8)
        round_rect(s, l, t, Inches(6.25), Inches(1.65), WHITE, LINE)
        ht = s.shapes.add_textbox(l + Inches(0.2), t + Inches(0.18), Inches(5.85), Inches(0.5))
        add_text(ht, [h], size=15, bold=True, color=RUST)
        bb = s.shapes.add_textbox(l + Inches(0.2), t + Inches(0.72), Inches(5.85), Inches(0.7))
        add_text(bb, [b], size=14, color=INK)
    notes(
        s,
        "予備、走らせないモデルです。特徴量工学の一部は、モデルを捨てることです。"
        "モデルが少ないのでは、と聞かれたら、問いを間違えたものを捨てた、と返します。"
        "AUCが高い分類を残すと、漏洩を成果と誤認します。六枚を左上から。\n\n"
        "性別、年齢でAUCが1。ラベルが特徴量の関数です。成果にしない。"
        "高リスク地区分類。地区は群であり、年によって帳票が欠落する。"
        "体重と対数体重。同義変換を回帰の前に落とす。"
        "適性スコアをXへ。同じ距離から作る。符号が反転する。"
        "Giスターと核密度を二重の証拠にしない。核密度は平滑強度で、局所統計の再発見ではない。"
        "ファイルがあるイコール主張できる、ではない。科学的カバレッジは品質判定。Prophetは診断のみです。\n\n"
        "残ったのは解ける三問です。",
    )

    # 予備 問答
    s = S()
    header_bar(s, "予備  ·  想定問答", "短く返す", None)
    qa = [
        ("何頭捕れたのが成果か", "成果は読み方と提案と検証設計。件数は入力。"),
        ("なぜ占有モデルでないか", "努力も不在記録も無い。土日ゼロが識別不能。"),
        ("AUC 0.64は失敗か", "空間ブロックした選択信号。失敗は漏洩の0.97。"),
        ("提案が乱数並みなのに出すのか", "出すのは手順と「昨年地図を固定するな」という提案。"),
        ("Prophetで人員を組めるか", "不可。ナイーブが勝つ。件数は努力量に追従する。"),
        ("画面は何を見せるか", "ブロックAUCと翌年カバレッジ。夜行性も0.97も出さない。"),
    ]
    for i, (q, a) in enumerate(qa):
        col, row = i % 2, i // 2
        l = Inches(0.4 + col * 6.45)
        t = Inches(1.42 + row * 1.8)
        round_rect(s, l, t, Inches(6.25), Inches(1.68), WHITE, LINE)
        qt = s.shapes.add_textbox(l + Inches(0.2), t + Inches(0.12), Inches(5.85), Inches(0.5))
        add_text(qt, [q], size=14, bold=True, color=NAVY)
        at = s.shapes.add_textbox(l + Inches(0.2), t + Inches(0.68), Inches(5.85), Inches(0.85))
        add_text(at, [a], size=13, color=INK)
    notes(
        s,
        "予備、想定問答です。短く返す。カードは問が上、答えが下です。件数に戻されたら、「それは入力です」と言います。六枚です。\n\n"
        "何頭捕れたのが成果か。成果は読み方と提案と検証設計。件数は入力です。"
        "なぜ占有モデルでないか。努力も不在記録も無い。土日ゼロが識別不能です。"
        "AUC 0.64は失敗か。空間ブロックした選択信号。失敗は漏洩の0.97です。"
        "提案が乱数並みなのに出すのか。出すのは手順と、「昨年地図を固定するな」という提案です。"
        "Prophetで人員を組めるか。不可。ナイーブが勝つ。件数は努力量に追従します。"
        "画面は何を見せるか。ブロックAUCと翌年カバレッジ。夜行性も0.97も出さない。\n\n"
        "答えは二文まで。スライドの文言から広げすぎない。",
    )

    # 終わり
    s = S()
    rect(s, Inches(0), Inches(0), W, H, CREAM)
    rect(s, Inches(0), Inches(0), Inches(0.18), H, NAVY)
    t = s.shapes.add_textbox(Inches(0.8), Inches(2.0), Inches(11.5), Inches(1.0))
    add_text(t, ["ご清聴ありがとうございました"], size=32, bold=True, color=NAVY)
    sub = s.shapes.add_textbox(Inches(0.8), Inches(3.3), Inches(11.5), Inches(2.4))
    add_text(
        sub,
        [
            "分析 → 処理 → 特徴量 → モデル → 洞察 → 提案 → システム",
            "主に出した数：ブロックAUC 0.64  ·  2025年配置 ≈ 乱数  ·  翌月はナイーブ",
            "",
            "次段の入力：檻の設置・点検・空振りを、1年度分だけでも。",
        ],
        size=16,
        color=GRAY,
        space_after=8,
    )
    notes(
        s,
        "ご清聴ありがとうございました。画面の三行で閉じます。頭数のグラフには戻りません。\n\n"
        "矢印。分析、処理、特徴量、モデル、洞察、提案、システム。"
        "主に出した数。ブロックAUC 0.64、2025年の配置は乱数並み、翌月はナイーブ。"
        "次段の入力。檻の設置、点検、空振りを、1年度分だけでも。"
        "それがあれば、成功率の話に進めます。持ち帰るのは読み方、提案、制限です。",
    )

    total = len(slides)
    skip_footer = {1, total}
    for i, sl in enumerate(slides, 1):
        texts = []
        for sh in sl.shapes:
            if sh.has_text_frame:
                texts.append("".join(p.text for p in sh.text_frame.paragraphs))
        blob = " ".join(texts)
        if "質疑" in blob and "15分" in blob:
            skip_footer.add(i)
        if i not in skip_footer:
            footer(sl, i, total)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    try:
        prs.save(OUT)
        return OUT, total
    except PermissionError:
        alt = OUT.with_name(OUT.stem + "_new.pptx")
        prs.save(alt)
        return alt, total


if __name__ == "__main__":
    path, n = build()
    print(f"Wrote {path}  ({n} slides)")
