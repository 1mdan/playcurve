import altair as alt
import pandas as pd
import streamlit as st

from app import service

INK, ACCENT, MUTED = "#1c1917", "#c2410c", "#a8a29e"
LEGEND = alt.Legend(title=None, orient="top")

st.set_page_config(page_title="PlayCurve", layout="centered")
st.markdown(
    """
    <style>
    h1, h2, h3 { font-family: Georgia, 'Times New Roman', serif; letter-spacing: -0.01em; }
    h1 { font-size: 2.6rem; line-height: 1.15; }
    .lead { font-size: 1.15rem; color: #44403c; line-height: 1.6; }
    </style>
    """,
    unsafe_allow_html=True,
)


def pct(x, d=0):
    return f"{x * 100:.{d}f}%"


def clean(chart):
    return (
        chart.configure_view(stroke=None)
        .configure_axis(
            domainColor="#d6d3d1", tickColor="#d6d3d1", labelColor="#57534e", titleColor="#57534e"
        )
        .configure_axisX(grid=False)
        .configure_axisY(grid=True, gridColor="#ece9e4")
    )


def show(chart):
    try:
        st.altair_chart(chart, width="stretch")
    except TypeError:  # старіші версії Streamlit
        st.altair_chart(chart, use_container_width=True)


games = service.all_games()
curves = service.cohort_curves()
ea = service.early_access_uplift()

# ---------- Вступ ----------
st.title("Чи втримає гра аудиторію після запуску?")
st.markdown(
    f"<p class='lead'>Ми зібрали місячну історію онлайну {len(games)} ігор Steam, подивились, "
    "як швидко гравці йдуть після релізу, хто втримує аудиторію і чи видно це заздалегідь. "
    "Нижче головні висновки, а в кінці можна перевірити будь-яку гру з вибірки.</p>",
    unsafe_allow_html=True,
)

m1, m2, m3 = st.columns(3)
m1.metric("Ігор у вибірці", len(games))
m2.metric(
    "Безкоштовні vs платні",
    f"{pct(curves['median_ret3']['free'])} vs {pct(curves['median_ret3']['paid'])}",
    help="Медіана частки онлайну першого місяця, що збереглась на 4-й місяць.",
)
m3.metric(
    "Реліз 1.0: ріст онлайну",
    f"×{ea['median_x']:.1f}" if ea["n"] else "—",
    help="Медіанне відношення онлайну в місяць релізу до попереднього місяця.",
)

# ---------- Висновок 1 ----------
st.header("1. Безкоштовні ігри тримають аудиторію значно краще")
rows = []
for key, label in (("paid", "Платні"), ("free", "Безкоштовні")):
    for p in curves[key]:
        rows.append({"k": p["k"], "retention": p["median"], "group": label})
curve_df = pd.DataFrame(rows)
chart = (
    alt.Chart(curve_df)
    .mark_line(strokeWidth=2.5)
    .encode(
        x=alt.X("k:Q", title="Місяців від першого місяця в даних"),
        y=alt.Y("retention:Q", title="Частка онлайну першого місяця", axis=alt.Axis(format="%")),
        color=alt.Color(
            "group:N",
            scale=alt.Scale(domain=["Платні", "Безкоштовні"], range=[INK, ACCENT]),
            legend=LEGEND,
        ),
    )
    .properties(height=320)
)
show(clean(chart))
st.caption(
    f"Медіана за іграми з чистим запуском: безкоштовних {curves['n']['free']}, платних "
    f"{curves['n']['paid']}. Різниця статистично помітна, але безкоштовних мало, тож точні "
    "відсотки наближені. Джерело: SteamCharts."
)

# ---------- Висновок 2 ----------
st.header("2. Реліз 1.0 працює як «другий запуск»")
if ea["n"]:
    st.markdown(
        f"Для {ea['n']} ігор із довгою історією до релізу (імовірно, ранній доступ) онлайн у "
        f"місяць релізу виріс у **×{ea['median_x']:.1f}** (медіана) відносно попереднього місяця, "
        f"і зріс у {pct(ea['share_up'])} із них."
    )
    st.caption(
        "Ознаку раннього доступу ми виводимо з розриву між датою релізу та початком історії, "
        "прямого прапорця в даних немає."
    )

# ---------- Висновок 3 ----------
st.header("3. Хто не втримає аудиторію, видно вже за два місяці")
st.markdown(
    "Головний ранній сигнал: утримання у 2-му місяці (онлайн 2-го місяця до 1-го). "
    "Цей один показник розрізняє ігри, що втримають і не втримають аудиторію, з ROC AUC ≈ 0.89 "
    "у крос-валідації. Логістична регресія на чотирьох ознаках дає 0.90 і 0.87 на часовій "
    "перевірці (навчання на іграх до 2024 року, тест на новіших), тобто статистично не краще "
    "за просте правило. Лише за даними місяця запуску передбачення помірні (AUC ≈ 0.73-0.79)."
)

# ---------- Конкретна гра ----------
st.header("Перевір гру")
names = [f"{g['name']} ({(g['release_date'] or '')[:4]})" for g in games]
default = next((i for i, g in enumerate(games) if g["name"] == "Elden Ring"), 0)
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

p = g["prediction"]
thr = p["threshold"] if p else 0.25
col1, col2 = st.columns(2)
with col1:
    st.markdown("**Прогноз моделі**")
    if p:
        st.metric(f"Імовірність утримати ≥{pct(thr)} онлайну", pct(p["survive_probability"]))
        st.progress(min(max(p["survive_probability"], 0.0), 1.0))
        st.caption(p["label"] + ("" if p["reliable"] else ". Прогноз ненадійний."))
    else:
        st.caption("Недоступний для цієї гри.")
with col2:
    st.markdown("**Що було насправді**")
    if g["actual"]:
        a = g["actual"]
        st.metric("Онлайн 4-го місяця до 1-го", pct(a["retention_m4"]))
        st.caption("Гра втримала аудиторію" if a["survived"] else "Гра не втримала аудиторію")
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

st.markdown("**Онлайн за місяцями**")
log = st.checkbox("Логарифмічна шкала", value=True)
long = s.melt(
    id_vars="month", value_vars=["avg", "peak"], var_name="metric", value_name="players"
)
long["metric"] = long["metric"].map({"avg": "Середній онлайн", "peak": "Пік"})
online = (
    alt.Chart(long)
    .mark_line(strokeWidth=2)
    .encode(
        x=alt.X("month:T", title=None),
        y=alt.Y(
            "players:Q",
            title="Гравців",
            scale=alt.Scale(type="log" if log else "linear"),
        ),
        color=alt.Color(
            "metric:N",
            scale=alt.Scale(domain=["Середній онлайн", "Пік"], range=[INK, MUTED]),
            legend=LEGEND,
        ),
    )
    .properties(height=280)
)
show(clean(online))

st.markdown("**Утримання аудиторії проти медіани когорти**")
key = "free" if g["is_free"] else "paid"
med = pd.DataFrame(curves[key]).rename(columns={"median": "retention"})
med["series"] = "Медіана когорти"
own = s.loc[s["k"] <= 24, ["k", "retention"]].copy()
own["series"] = g["name"]
data = pd.concat([own, med])
yscale = alt.Scale(type="log")
lines = (
    alt.Chart(data)
    .mark_line(strokeWidth=2.5)
    .encode(
        x=alt.X("k:Q", title="Місяців від першого місяця в даних"),
        y=alt.Y(
            "retention:Q",
            title="Частка онлайну першого місяця",
            scale=yscale,
            axis=alt.Axis(format="%"),
        ),
        color=alt.Color(
            "series:N",
            scale=alt.Scale(domain=[g["name"], "Медіана когорти"], range=[ACCENT, MUTED]),
            legend=LEGEND,
        ),
    )
)
rule = (
    alt.Chart(pd.DataFrame({"y": [thr]}))
    .mark_rule(strokeDash=[4, 4], color="#78716c")
    .encode(y=alt.Y("y:Q", scale=yscale))
)
show(clean(alt.layer(lines, rule).properties(height=300)))
st.caption(f"Пунктир: поріг «вижила» ({pct(thr)} онлайну першого місяця).")

# ---------- Обмеження ----------
st.header("Про дані й обмеження")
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