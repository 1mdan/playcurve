import altair as alt
import pandas as pd
import streamlit as st

from app import service

AMBER, LIGHT, MUTED = "#f59e0b", "#e7e5e4", "#78716c"
AXIS, GRID, DOMAIN = "#a8a29e", "#262a33", "#3a3f4b"
LEGEND = alt.Legend(title=None, orient="top")
RET_TICKS = [0.01, 0.03, 0.1, 0.3, 1, 3, 10, 30, 100]
PLAYER_TICKS = [100, 300, 1000, 3000, 10000, 30000, 100000, 300000, 1000000]

# ROC AUC з notebooks/02_model.ipynb (повторна крос-валідація). Оновлювати вручну.
AUC = [
    ("Випадкове вгадування", 0.50),
    ("Лише «безкоштовна чи ні»", 0.613),
    ("Лише дані місяця запуску", 0.779),
    ("Правило: утримання у 2-му місяці", 0.887),
    ("Логістична регресія, 4 ознаки", 0.904),
]

st.set_page_config(page_title="PlayCurve", layout="wide")
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&display=swap');
    .stApp {
        background-color: #0e1013;
        background-image: radial-gradient(rgba(245,158,11,0.09) 1px, transparent 1px);
        background-size: 26px 26px;
    }
    .block-container { max-width: 1180px; padding-top: 3rem; padding-bottom: 5rem; }
    .stApp a { color: #f59e0b !important; }
    .stApp h1, .stApp h2, .stApp h3 {
        font-family: 'Fraunces', Georgia, serif !important;
        font-weight: 700; letter-spacing: -0.01em;
    }
    .stApp h1 { font-size: 3rem !important; line-height: 1.1 !important; }
    .eyebrow {
        color: #f59e0b; font-size: 0.78rem; letter-spacing: 0.14em;
        text-transform: uppercase; font-weight: 600; margin: 3.2rem 0 0.2rem;
    }
    .lead { font-size: 1.12rem; color: #c9c5bf; line-height: 1.65; }
    .bignum {
        font-family: 'Fraunces', Georgia, serif; font-size: 4.2rem;
        line-height: 1; color: #f59e0b; font-weight: 700;
    }
    .bigcap { color: #a8a29e; margin: 0.4rem 0 1rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


def pct(x, d=0):
    return f"{x * 100:.{d}f}%"


def eyebrow(text, first=False):
    style = " style='margin-top:0'" if first else ""
    st.markdown(f"<div class='eyebrow'{style}>{text}</div>", unsafe_allow_html=True)


def clean(chart):
    return (
        chart.configure_view(stroke=None)
        .configure_axis(domainColor=DOMAIN, tickColor=DOMAIN, labelColor=AXIS, titleColor=AXIS)
        .configure_axisX(grid=False)
        .configure_axisY(grid=True, gridColor=GRID)
        .configure_legend(labelColor=LIGHT)
    )


def show(chart):
    try:
        st.altair_chart(chart, width="stretch")
    except TypeError:  # старіші версії Streamlit
        st.altair_chart(chart, use_container_width=True)


games = service.all_games()
curves = service.cohort_curves()
ea = service.early_access_uplift()

all_curve = pd.DataFrame(curves["all"]).rename(columns={"median": "retention"})
r3 = float(all_curve.loc[all_curve["k"] == 3, "retention"].iloc[0])
lost3 = round((1 - r3) * 100)

# ---------- Hero ----------
left, right = st.columns([1.15, 1], gap="large")
with left:
    eyebrow("PlayCurve · аналітика Steam", first=True)
    st.title("Чи втримає гра аудиторію після запуску?")
    st.markdown(
        f"<p class='lead'>Ми зібрали місячну історію онлайну {len(games)} ігор Steam, "
        "подивились, як швидко гравці йдуть після релізу, хто втримує аудиторію і чи видно "
        "це заздалегідь. Нижче головні висновки, а в кінці можна перевірити будь-яку гру "
        "з вибірки.</p>",
        unsafe_allow_html=True,
    )
    m1, m2, m3, m4 = st.columns(4)
m1.metric("Ігор у вибірці", len(games))
m2.metric(
    "Безкоштовні, 4-й місяць",
    pct(curves["median_ret3"]["free"]),
    help="Медіана частки онлайну першого місяця, що збереглась на 4-й місяць.",
)
m3.metric("Платні, 4-й місяць", pct(curves["median_ret3"]["paid"]))
m4.metric(
    "Реліз 1.0: ріст онлайну",
    f"×{ea['median_x']:.1f}" if ea["n"] else "—",
    help="Медіанне відношення онлайну в місяць релізу до попереднього місяця.",
)
with right:
    st.markdown(
        f"<div class='bignum'>{lost3}%</div>"
        f"<div class='bigcap'>онлайну типова гра втрачає за перші три місяці "
        f"(медіана по {curves['n']['all']} іграх)</div>",
        unsafe_allow_html=True,
    )
    decay = (
        alt.Chart(all_curve)
        .mark_area(color=AMBER, fillOpacity=0.2, line={"color": AMBER, "strokeWidth": 2.5})
        .encode(
            x=alt.X(
                "k:Q", title="Місяців від першого місяця в даних", axis=alt.Axis(tickCount=6)
            ),
            y=alt.Y(
                "retention:Q",
                title=None,
                scale=alt.Scale(domain=[0, 1]),
                axis=alt.Axis(format="%"),
            ),
        )
        .properties(height=220)
    )
    show(clean(decay))

# ---------- 01: ціна ----------
eyebrow("01 · Ціна")
a, b = st.columns([1, 1.5], gap="large")
with a:
    st.header("Безкоштовні ігри тримають аудиторію значно краще")
    st.markdown(
        f"На 4-й місяць безкоштовні ігри зберігають медіанно "
        f"**{pct(curves['median_ret3']['free'])}** онлайну першого місяця, платні лише "
        f"**{pct(curves['median_ret3']['paid'])}**."
    )
    st.caption(
        f"Медіана за іграми з чистим запуском: безкоштовних {curves['n']['free']}, платних "
        f"{curves['n']['paid']}. Різниця статистично помітна, але безкоштовних мало, тож "
        "точні відсотки наближені. Джерело: SteamCharts."
    )
with b:
    rows = [
        {"k": pt["k"], "retention": pt["median"], "group": label}
        for key, label in (("paid", "Платні"), ("free", "Безкоштовні"))
        for pt in curves[key]
    ]
    chart = (
        alt.Chart(pd.DataFrame(rows))
        .mark_line(strokeWidth=2.5)
        .encode(
            x=alt.X("k:Q", title="Місяців від першого місяця в даних"),
            y=alt.Y(
                "retention:Q", title="Частка онлайну першого місяця", axis=alt.Axis(format="%")
            ),
            color=alt.Color(
                "group:N",
                scale=alt.Scale(domain=["Платні", "Безкоштовні"], range=[LIGHT, AMBER]),
                legend=LEGEND,
            ),
        )
        .properties(height=320)
    )
    show(clean(chart))

# ---------- 02: реліз 1.0 ----------
eyebrow("02 · Реліз 1.0")
a, b = st.columns([1, 1.5], gap="large")
with a:
    st.header("Реліз 1.0 працює як «другий запуск»")
    if ea["n"]:
        st.markdown(f"<div class='bignum'>×{ea['median_x']:.1f}</div>", unsafe_allow_html=True)
        st.markdown(
            f"<div class='bigcap'>медіанний ріст онлайну в місяць релізу відносно "
            f"попереднього, зріс у {pct(ea['share_up'])} із {ea['n']} ігор</div>",
            unsafe_allow_html=True,
        )
        st.caption(
            "Це ігри з довгою історією до релізу (імовірно, ранній доступ). Ознаку виводимо з "
            "розриву між датою релізу та початком історії, прямого прапорця в даних немає."
        )
with b:
    if ea["n"]:
        vals = sorted(ea["values"])
        yscale = alt.Scale(type="log")
        dots = (
            alt.Chart(pd.DataFrame({"i": range(1, len(vals) + 1), "x": vals}))
            .mark_circle(size=55, opacity=0.9, color=AMBER)
            .encode(
                x=alt.X(
                    "i:Q",
                    title="Кожна точка це гра, від найменшого росту до найбільшого",
                    axis=alt.Axis(labels=False, ticks=False),
                ),
                y=alt.Y(
                    "x:Q",
                    title="Онлайн у місяць релізу до попереднього",
                    scale=yscale,
                    axis=alt.Axis(
                        values=[0.5, 1, 2, 5, 10, 30, 100], labelExpr="'×' + datum.value"
                    ),
                ),
            )
        )
        one = (
            alt.Chart(pd.DataFrame({"y": [1]}))
            .mark_rule(color=LIGHT, strokeDash=[4, 4])
            .encode(y=alt.Y("y:Q", scale=yscale))
        )
        show(clean(alt.layer(dots, one).properties(height=320)))
        st.caption("Пунктир ×1: онлайн не змінився. Майже всі точки вище нього.")

# ---------- 03: модель ----------
eyebrow("03 · Передбачення")
a, b = st.columns([1, 1.5], gap="large")
with a:
    st.header("Хто не втримає аудиторію, видно вже за два місяці")
    st.markdown(
        "Головний ранній сигнал: утримання у 2-му місяці (онлайн 2-го місяця до 1-го). "
        "Логістична регресія на чотирьох ознаках дає AUC 0.87 на часовій перевірці "
        "(навчання на іграх до 2024 року, тест на новіших), тобто статистично не краще за "
        "просте правило. Лише за даними місяця запуску передбачення помірні."
    )
    st.caption(
        "ROC AUC: 0.5 означає вгадування, 1.0 ідеал. Різниця між двома найкращими "
        "варіантами менша за розкид між фолдами (±0.03)."
    )
with b:
    auc_df = pd.DataFrame(AUC, columns=["name", "auc"])
    auc_df["start"] = 0.5
    scale = alt.Scale(domain=[0.5, 1.0], nice=False)
    y = alt.Y("name:N", sort=None, title=None, axis=alt.Axis(labelLimit=300))
    base = alt.Chart(auc_df).encode(y=y)
    stem = base.mark_rule(color=DOMAIN, strokeWidth=3).encode(
        x=alt.X("start:Q", scale=scale, title="ROC AUC (крос-валідація)"),
        x2="auc:Q",
    )
    dots = base.mark_circle(size=170, opacity=1).encode(
        x=alt.X("auc:Q", scale=scale),
        color=alt.condition(alt.datum.auc >= 0.88, alt.value(AMBER), alt.value(MUTED)),
    )
    labels = base.mark_text(align="left", dx=12, color=LIGHT).encode(
        x=alt.X("auc:Q", scale=scale), text=alt.Text("auc:Q", format=".2f")
    )
    show(clean(alt.layer(stem, dots, labels).properties(height=280)))

# ---------- 04: конкретна гра ----------
eyebrow("04 · Перевір гру")
st.header("Подивись на будь-яку гру з вибірки")
with st.container(border=True):
    names = [f"{g['name']} ({(g['release_date'] or '')[:4]})" for g in games]
    default = next((i for i, g in enumerate(games) if g["name"].lower() == "elden ring"), 0)
    choice = st.selectbox(
        "Гра з вибірки (можна почати вводити назву)",
        range(len(games)),
        index=default,
        format_func=lambda i: names[i],
    )
    g = service.analyze(games[choice]["appid"])

    st.subheader(g["name"])
    meta = [g["release_date"], g["genres"], "безкоштовна" if g["is_free"] else "платна"]
    st.caption(" · ".join(x for x in meta if x))
    for w in g["warnings"]:
        st.warning(w)

    pred = g["prediction"]
    thr = pred["threshold"] if pred else 0.25
    k1, k2 = st.columns(2, gap="large")
    with k1:
        st.markdown("**Прогноз моделі**")
        if pred:
            st.metric(
                f"Імовірність утримати ≥{pct(thr)} онлайну", pct(pred["survive_probability"])
            )
            st.progress(min(max(pred["survive_probability"], 0.0), 1.0))
            st.caption(pred["label"] + ("" if pred["reliable"] else ". Прогноз ненадійний."))
        else:
            st.caption("Недоступний для цієї гри.")
    with k2:
        st.markdown("**Що було насправді**")
        if g["actual"]:
            st.metric("Онлайн 4-го місяця до 1-го", pct(g["actual"]["retention_m4"]))
            st.caption(
                "Гра втримала аудиторію" if g["actual"]["survived"] else "Гра не втримала аудиторію"
            )
        elif g.get("launch_uplift"):
            u = g["launch_uplift"]
            st.metric(f"Реліз 1.0 ({u['month']})", f"×{u['x']:.1f}")
            st.caption(
                "Онлайн відносно попереднього місяця. Для ігор із довгою історією до релізу "
                "оцінка «втримала / не втримала» не рахується."
            )
        else:
            st.caption("Немає даних для 4-го місяця або невідома дата релізу.")

    s = pd.DataFrame(g["series"])
    s["month"] = pd.to_datetime(s["month"])

    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.markdown("**Онлайн за місяцями**")
        log = st.checkbox("Логарифмічна шкала", value=True)
        long = s.melt(
            id_vars="month", value_vars=["avg", "peak"], var_name="metric", value_name="players"
        )
        long["metric"] = long["metric"].map({"avg": "Середній онлайн", "peak": "Пік"})
        y_axis = (
            alt.Axis(format="~s", values=PLAYER_TICKS) if log else alt.Axis(format="~s")
        )
        online = (
            alt.Chart(long)
            .mark_line(strokeWidth=2)
            .encode(
                x=alt.X(
                    "month:T",
                    title=None,
                    axis=alt.Axis(format="%Y", tickCount="year", labelAngle=0),
                ),
                y=alt.Y(
                    "players:Q",
                    title="Гравців",
                    scale=alt.Scale(type="log" if log else "linear"),
                    axis=y_axis,
                ),
                color=alt.Color(
                    "metric:N",
                    scale=alt.Scale(domain=["Середній онлайн", "Пік"], range=[LIGHT, MUTED]),
                    legend=LEGEND,
                ),
            )
            .properties(height=300)
        )
        show(clean(online))
    with c2:
        st.markdown("**Утримання аудиторії проти медіани когорти**")
        st.caption(f"Пунктир: поріг «вижила» ({pct(thr)} онлайну першого місяця).")
        key = "free" if g["is_free"] else "paid"
        med = pd.DataFrame(curves[key]).rename(columns={"median": "retention"})
        med["series"] = "Медіана когорти"
        own = s.loc[s["k"] <= 24, ["k", "retention"]].copy()
        own["series"] = g["name"]
        yscale = alt.Scale(type="log")
        lines = (
            alt.Chart(pd.concat([own, med]))
            .mark_line(strokeWidth=2.5)
            .encode(
                x=alt.X("k:Q", title="Місяців від першого місяця в даних"),
                y=alt.Y(
                    "retention:Q",
                    title="Частка онлайну першого місяця",
                    scale=yscale,
                    axis=alt.Axis(format="%", values=RET_TICKS),
                ),
                color=alt.Color(
                    "series:N",
                    scale=alt.Scale(domain=[g["name"], "Медіана когорти"], range=[AMBER, MUTED]),
                    legend=LEGEND,
                ),
            )
        )
        rule = (
            alt.Chart(pd.DataFrame({"y": [thr]}))
            .mark_rule(strokeDash=[4, 4], color=LIGHT)
            .encode(y=alt.Y("y:Q", scale=yscale))
        )
        show(clean(alt.layer(lines, rule).properties(height=300)))

# ---------- Обмеження ----------
eyebrow("Методологія")
st.header("Про дані й обмеження")
with st.container(border=True):
    st.markdown(
        """
- Джерела: Steam Store API (деталі гри), SteamCharts (місячна історія онлайну), SteamSpy (список ігор).
- Вибірка зміщена до популярних ігор: список відсортований за кількістю власників за весь час.
- «Вижила» означає, що на 4-й місяць збережено щонайменше 25% онлайну першого місяця. «Перший місяць» береться з історії SteamCharts.
- Ціна поточна (знімок SteamSpy), а не ціна на запуску.
- Усе це спостереження на нерандомізованих даних, а не причинні висновки.
"""
    )
st.markdown("[Код і методологія на GitHub](https://github.com/1mdan/playcurve)")