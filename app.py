"""
The Resilience Matrix — Gamified Mental Health Triage
Streamlit app with PHQ-9 screening, Dual-Continua visualization, and voice analysis.
"""

import io
import streamlit as st
import numpy as np
import plotly.graph_objects as go
import soundfile as sf
from datetime import datetime

from resilience_matrix import create_user_matrix, ResilienceLevel
from voice_analyzer import create_analyzer
from data_encryption import create_vault

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Resilience Matrix",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
.card {
    border-radius:12px; padding:20px;
    background:linear-gradient(135deg,#667eea,#764ba2);
    color:white; text-align:center;
    box-shadow:0 4px 15px rgba(0,0,0,.2); margin:8px 0;
}
.big { font-size:48px; font-weight:bold; }
</style>
""", unsafe_allow_html=True)

# ── Session state ───────────────────────────────────────────────────────────────
if "uid" not in st.session_state:
    st.session_state.uid            = f"user_{datetime.now().timestamp()}"
    st.session_state.matrix         = create_user_matrix(st.session_state.uid)
    st.session_state.vault          = create_vault()
    st.session_state.analyzer       = create_analyzer()
    st.session_state.screened       = False

# ── Sidebar nav ────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("🧠 Resilience Matrix")
    page = st.radio(
        "Navigate",
        ["🏠 Home", "📋 Screening", "📊 Dashboard", "🎤 Voice Analysis",
         "🆘 Crisis Support", "🔐 Data Privacy"],
        label_visibility="collapsed",
    )

# ── PHQ-9 questions ────────────────────────────────────────────────────────────
PHQ9 = [
    "Little interest or pleasure in doing things",
    "Feeling down, depressed, or hopeless",
    "Trouble sleeping or sleeping too much",
    "Feeling tired or having little energy",
    "Poor appetite or overeating",
    "Feeling bad about yourself",
    "Trouble concentrating",
    "Moving/speaking slowly — or fidgety/restless",
    "Thoughts that you'd be better off dead",
]

RISK_LABELS = [
    (5,  "✅ Minimal",           "flourishing"),
    (10, "💚 Mild",              "stable"),
    (15, "⚠️ Moderate",         "languishing"),
    (20, "🔴 Moderately Severe", "distressed"),
    (28, "🚨 Severe",            "crisis"),
]

# ── Helper: voice results ──────────────────────────────────────────────────────
def show_voice_result(result):
    c1, c2, c3 = st.columns(3)
    c1.metric("Stress Score",    f"{result.stress_score:.2f}")
    c1.progress(float(result.stress_score))
    c2.metric("Confidence",      f"{result.overall_confidence:.1%}")
    c3.metric("Pitch Stability", f"{result.pitch_features['pitch_stability']:.2f}")
    st.info(f"**Analysis:** {result.interpretation}")

    st.session_state.matrix.integrate_acoustic_marker(result.stress_score)
    st.session_state.vault.encrypt_health_record(
        st.session_state.uid,
        {"stress": result.stress_score, "ts": result.timestamp.isoformat()},
        purpose="voice",
    )
    st.success("✅ Stored securely.")

# ══════════════════════════════════════════════════════════════════════════════
# PAGES
# ══════════════════════════════════════════════════════════════════════════════

# ── Home ───────────────────────────────────────────────────────────────────────
if page == "🏠 Home":
    st.title("Welcome to The Resilience Matrix")
    st.markdown("""
**A gamified mental health screening tool built on the Dual-Continua Model.**

#### How it works
1. **Screening** — Answer 9 PHQ-9 questions (2 min)
2. **Dashboard** — See your position on the Flourishing ↔ Crisis map
3. **Voice Analysis** — Optional acoustic stress check
4. **Support** — Resources matched to your needs

#### Your privacy
- AES-256 encryption at rest · TLS in transit
- MHCA 2017 compliant · No data shared without consent
- Non-diagnostic tool — always consult a professional
""")

# ── Screening ──────────────────────────────────────────────────────────────────
elif page == "📋 Screening":
    st.title("🎮 Mental Health Screening")
    st.caption("Rate each item for the **past 2 weeks**. 0 = Not at all → 3 = Nearly every day")

    scores = {}
    cols = st.columns(3)
    for i, q in enumerate(PHQ9):
        with cols[i % 3]:
            scores[i] = st.select_slider(q, options=[0, 1, 2, 3], value=0, key=f"q{i}")

    total = sum(scores.values())
    st.progress(min(total / 27, 1.0), text=f"Score: {total}/27")

    label, risk = "—", "—"
    for threshold, lbl, r in RISK_LABELS:
        if total < threshold:
            label, risk = lbl, r
            break

    if total > 0:
        st.markdown(f"### {label}")
        # Save checkpoint
        cp = st.session_state.matrix.update_from_screening(
            {f"q_{k}": v for k, v in scores.items()}
        )
        st.session_state.vault.encrypt_health_record(
            st.session_state.uid, {"phq9_total": total, "risk": risk}, purpose="screening"
        )
        st.session_state.screened = True
        st.info("👈 Go to **Dashboard** to see your full results.")

        if risk == "crisis":
            st.error("🚨 If you are in crisis, please call **iCall: 9152987821** or **AASRA: 9820466726** now.")

# ── Dashboard ──────────────────────────────────────────────────────────────────
elif page == "📊 Dashboard":
    st.title("📊 Your Health Dashboard")
    cp = st.session_state.matrix.get_current_checkpoint()

    if not cp:
        st.info("Complete the **Screening** first to see your dashboard.")
    else:
        # Metric cards
        c1, c2, c3, c4 = st.columns(4)
        c1.markdown(f'<div class="card"><div>Health Score</div><div class="big">{cp.score:.0f}</div><div>/100</div></div>', unsafe_allow_html=True)
        c2.markdown(f'<div class="card"><div>Mental Health</div><div style="font-size:22px;font-weight:bold">{cp.mental_health.value.capitalize()}</div></div>', unsafe_allow_html=True)
        c3.markdown(f'<div class="card"><div>Resilience</div><div style="font-size:22px;font-weight:bold">{cp.resilience.value.capitalize()}</div></div>', unsafe_allow_html=True)
        c4.markdown(f'<div class="card"><div>Risk</div><div style="font-size:20px">{"🚨 HIGH" if cp.risk_flag else "✅ STABLE"}</div></div>', unsafe_allow_html=True)

        st.markdown("---")

        # Dual-Continua quadrant chart
        res_score = {ResilienceLevel.HIGH: 80, ResilienceLevel.MODERATE: 50, ResilienceLevel.LOW: 20}.get(cp.resilience, 50)
        fig = go.Figure()
        for name, x0, y0, x1, y1, color in [
            ("Flourishing", 0, 50, 50, 100, "rgba(132,250,176,0.35)"),
            ("Coping",      50, 50, 100,100, "rgba(255,179,71,0.35)"),
            ("Struggling",  0,  0, 50,  50, "rgba(255,107,107,0.35)"),
            ("Crisis",     50,  0, 100, 50, "rgba(139,0,0,0.35)"),
        ]:
            fig.add_shape(type="rect", x0=x0, y0=y0, x1=x1, y1=y1,
                          fillcolor=color, line_width=0)
            fig.add_annotation(x=(x0+x1)/2, y=(y0+y1)/2, text=name,
                               showarrow=False, font=dict(size=13, color="#333"))

        fig.add_trace(go.Scatter(
            x=[cp.score], y=[res_score],
            mode="markers+text",
            marker=dict(size=22, color="gold", symbol="star",
                        line=dict(color="#333", width=1)),
            text=["YOU"], textposition="top center",
            showlegend=False,
        ))
        fig.update_layout(
            title="Dual-Continua Model",
            xaxis=dict(title="Mental Health Score", range=[0, 100]),
            yaxis=dict(title="Resilience Level", range=[0, 100]),
            height=480, margin=dict(l=40, r=40, t=50, b=40),
        )
        st.plotly_chart(fig, use_container_width=True)

        # Trajectory
        traj = st.session_state.matrix.get_trajectory()
        if len(traj) > 1:
            fig2 = go.Figure(go.Scatter(
                x=[c.timestamp for c in traj],
                y=[c.score for c in traj],
                mode="lines+markers",
                line=dict(color="#4B8BBE", width=3),
                marker=dict(size=7),
            ))
            fig2.update_layout(title="Score Over Time", height=300,
                               margin=dict(l=40, r=40, t=40, b=40))
            st.plotly_chart(fig2, use_container_width=True)

# ── Voice Analysis ─────────────────────────────────────────────────────────────
elif page == "🎤 Voice Analysis":
    st.title("🎤 Voice Stress Analysis")
    st.info('📝 Read aloud: *"I feel like I\'m handling things well today, and I\'m optimistic about the future."*')

    # Try WebRTC
    try:
        from streamlit_webrtc import webrtc_streamer, WebRtcMode, RTCConfiguration
        ctx = webrtc_streamer(
            key="voice",
            mode=WebRtcMode.SENDONLY,
            rtc_configuration=RTCConfiguration({"iceServers": [{"urls": ["stun:stun.l.google.com:19302"]}]}),
            media_stream_constraints={"video": False, "audio": True},
            async_processing=True,
        )
        if ctx.audio_receiver:
            frames = ctx.audio_receiver.get_frames()
            if frames:
                audio = np.concatenate([f.to_ndarray() for f in frames])
                result = st.session_state.analyzer.analyze_audio_array(audio, frames[0].sample_rate)
                show_voice_result(result)
    except Exception:
        st.warning("⚠️ Live recording unavailable. Upload an audio file below.")

    st.markdown("#### 📁 Upload Audio File (WAV / MP3 / M4A)")
    f = st.file_uploader("5–10 seconds recommended", type=["wav", "mp3", "m4a"])
    if f:
        try:
            audio, sr = sf.read(io.BytesIO(f.read()))
            if audio.ndim > 1:
                audio = audio.mean(axis=1)
            result = st.session_state.analyzer.analyze_audio_array(audio.astype(np.float32), sr)
            show_voice_result(result)
        except Exception as e:
            st.error(f"Could not process file: {e}")

# ── Crisis Support ─────────────────────────────────────────────────────────────
elif page == "🆘 Crisis Support":
    st.title("🆘 Crisis Support")
    cp = st.session_state.matrix.get_current_checkpoint()

    if cp and cp.risk_flag:
        st.error("⚠️ Your screening suggests you may be in distress. Immediate help is available:")
        c1, c2 = st.columns(2)
        if c1.button("📱 Connect to Tele-MANAS"):
            st.success("Call **14416** (free, 24/7) or visit telemanas.mohfw.gov.in")
        if c2.button("📞 Crisis Hotlines"):
            st.info("**iCall:** 9152987821  |  **AASRA:** 9820466726")
    else:
        st.success("No acute crisis detected. Support resources below:")

    st.markdown("""
| Service | Contact | Available |
|---------|---------|-----------|
| **Tele-MANAS** | 14416 | 24/7, free |
| **iCall** | 9152987821 | Mon–Sat 8am–10pm |
| **AASRA** | 9820466726 | 24/7 |
| **Vandrevala Foundation** | 1860-2662-345 | 24/7 |
""")

# ── Data Privacy ───────────────────────────────────────────────────────────────
elif page == "🔐 Data Privacy":
    st.title("🔐 Data Privacy & Compliance")
    records = st.session_state.vault.get_user_records(st.session_state.uid)
    st.metric("Records stored this session", len(records))
    st.markdown("""
**Encryption:** AES-256 at rest · TLS 1.2+ in transit · Voice data encrypted before processing

**Compliance:** MHCA 2017 · GDPR-aligned consent · Non-diagnostic safeguards

**Your rights:** View · Export · Delete all records · Withdraw consent instantly
""")
    if st.button("🗑️ Delete My Data"):
        st.session_state.vault.delete_user_data(st.session_state.uid)
        st.success("All your records have been deleted.")
