import streamlit as st
import streamlit.components.v1 as components
import re


def show_page():
    html_content = """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@300;400;500;700&family=Syne:wght@400;600;700;800&family=Inter:wght@400;500;600&display=swap');

      /* Hide Streamlit elements */
      #MainMenu, header, footer, [data-testid="stToolbar"],
      [data-testid="stDecoration"],
      [data-testid="stSidebarCollapsedControl"],
      section[data-testid="stSidebar"] {
        display: none !important;
      }

      /* Remove padding and margins */
      .main, .block-container,
      [data-testid="stAppViewContainer"],
      [data-testid="stMainBlockContainer"] {
        padding: 0 !important;
        margin: 0 !important;
        max-width: 100% !important;
      }

      /* Global styles */
      html, body {
        background: #030305 !important;
        overflow-x: hidden;
        font-family: 'DM Sans', sans-serif;
      }

      /* ---------------- Cursor Glow ---------------- */
      #cursor-glow {
        position: fixed;
        top: 0;
        left: 0;
        width: 600px;
        height: 600px;
        background: radial-gradient(circle, rgba(124, 58, 237, 0.15) 0%, rgba(59, 130, 246, 0.05) 40%, transparent 70%);
        border-radius: 50%;
        transform: translate(-50%, -50%);
        pointer-events: none;
        z-index: 1;
        filter: blur(40px);
        opacity: 0;
        transition: opacity 0.5s ease;
      }

      /* Container */
      .landing-container {
        position: relative;
        min-height: 100vh;
        width: 100vw;
        background: #030305;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        overflow: hidden;
      }

      /* Noise texture */
      .landing-container::before {
        content: '';
        position: fixed;
        inset: 0;
        background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 512 512' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.75' numOctaves='4'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='1'/%3E%3C/svg%3E");
        opacity: 0.04;
        pointer-events: none;
        z-index: 1;
      }

      /* Glowing aura background */
      .aura-bg {
        position: fixed;
        inset: 0;
        z-index: 2;
        pointer-events: none;
      }

      .glow-center {
        position: absolute;
        left: 50%;
        top: 50%;
        transform: translate(-50%, -50%);
        width: 900px;
        height: 600px;
        background: radial-gradient(ellipse, rgba(139, 92, 246, 0.6) 0%, rgba(59, 130, 246, 0.4) 30%, transparent 70%);
        filter: blur(90px);
        animation: glow-pulse 8s ease-in-out infinite alternate;
      }

      .glow-outer {
        position: absolute;
        left: 50%;
        top: 50%;
        transform: translate(-50%, -50%);
        width: 1400px;
        height: 800px;
        background: radial-gradient(ellipse, rgba(76, 29, 149, 0.3) 0%, transparent 60%);
        filter: blur(120px);
        animation: glow-pulse 12s ease-in-out infinite alternate-reverse;
      }

      @keyframes glow-pulse {
        0% { opacity: 0.7; transform: translate(-50%, -50%) scale(1); }
        100% { opacity: 1; transform: translate(-50%, -50%) scale(1.1); }
      }

      /* Navigation */
      .nav-bar {
        position: fixed;
        top: 0;
        left: 0;
        right: 0;
        z-index: 100;
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 20px 40px;
        background: linear-gradient(180deg, rgba(3,3,5,0.9) 0%, transparent 100%);
      }

      .nav-logo {
        display: flex;
        align-items: center;
        gap: 10px;
        text-decoration: none;
        color: white;
      }

      .logo-icon {
        width: 32px;
        height: 32px;
        border-radius: 8px;
        background: linear-gradient(135deg, #7c3aed, #3b82f6);
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 16px;
        box-shadow: 0 0 20px rgba(124, 58, 237, 0.5);
      }

      .logo-text {
        font-family: 'Syne', sans-serif;
        font-weight: 700;
        font-size: 16px;
        color: #f1f5f9;
      }

      .nav-links {
        display: flex;
        gap: 30px;
        list-style: none;
        margin: 0;
        padding: 0;
      }

      .nav-links a {
        color: rgba(203, 213, 225, 0.7) !important;
        text-decoration: none !important;
        border-bottom: none !important;
        font-family: 'Inter', sans-serif !important;
        font-size: 14px;
        font-weight: 500 !important;
        transition: color 0.2s;
      }

      .nav-links a:hover {
        color: #e2e8f0 !important;
      }

      .nav-signin {
        padding: 8px 20px;
        border-radius: 100px;
        background: rgba(139,92,246,0.1);
        border: 1px solid rgba(139,92,246,0.4) !important;
        color: #c4b5fd !important;
        text-decoration: none !important;
        border-bottom: none !important;
        font-family: 'Inter', sans-serif !important;
        font-weight: 500 !important;
        font-size: 14px;
        transition: all 0.3s;
      }

      .nav-signin:hover {
        background: rgba(139,92,246,0.2);
        box-shadow: 0 0 20px rgba(139,92,246,0.3);
        color: white !important;
      }

      /* Hero section */
      .hero-section {
        position: relative;
        z-index: 10;
        text-align: center;
        padding: 0 20px;
        max-width: 900px;
        animation: fade-in 1s ease-out;
      }

      @keyframes fade-in {
        from { opacity: 0; transform: translateY(30px); }
        to { opacity: 1; transform: translateY(0); }
      }

      .badge {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        padding: 6px 16px;
        border-radius: 100px;
        background: rgba(139,92,246,0.1);
        border: 1px solid rgba(139,92,246,0.3);
        color: #a78bfa;
        font-size: 11px;
        font-weight: 500;
        text-transform: uppercase;
        letter-spacing: 0.1em;
        margin-bottom: 30px;
      }

      .badge-dot {
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background: #7c3aed;
        box-shadow: 0 0 8px #7c3aed;
        animation: pulse-dot 2s ease-in-out infinite;
      }

      @keyframes pulse-dot {
        0%, 100% { opacity: 1; }
        50% { opacity: 0.5; }
      }

      .hero-title {
        font-family: 'Syne', sans-serif;
        font-weight: 800;
        font-size: clamp(3rem, 8vw, 5.5rem);
        line-height: 1.1;
        letter-spacing: -0.02em;
        margin-bottom: 25px;
        background: linear-gradient(160deg, #ffffff 0%, #e0e7ff 30%, #c4b5fd 60%, #a78bfa 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
      }

      .hero-subtitle {
        font-family: 'Inter', sans-serif;
        font-size: clamp(1rem, 2vw, 1.2rem);
        font-weight: 300;
        font-style: italic;
        color: rgba(148, 163, 184, 0.8);
        line-height: 1.7;
        margin-bottom: 45px;
        max-width: 600px;
        margin-left: auto;
        margin-right: auto;
      }

      .cta-buttons {
        display: flex;
        gap: 15px;
        justify-content: center;
        flex-wrap: wrap;
        margin-bottom: 60px;
      }

      .btn-primary {
        padding: 15px 32px;
        border-radius: 100px;
        background: linear-gradient(135deg, #7c3aed 0%, #4f46e5 50%, #3b82f6 100%);
        color: white !important;
        text-decoration: none !important;
        border-bottom: none !important;
        font-family: 'Inter', sans-serif !important;
        font-weight: 500 !important;
        font-size: 16px;
        border: none !important;
        cursor: pointer;
        box-shadow: 0 0 30px rgba(124,58,237,0.5);
        transition: all 0.3s;
        display: inline-flex;
        align-items: center;
        gap: 8px;
      }

      .btn-primary:hover {
        transform: translateY(-2px);
        box-shadow: 0 0 40px rgba(124,58,237,0.7);
      }

      .btn-secondary {
        padding: 15px 32px;
        border-radius: 100px;
        background: rgba(139,92,246,0.1);
        border: 1px solid rgba(139,92,246,0.3) !important;
        color: rgba(196, 181, 253, 0.9) !important;
        text-decoration: none !important;
        border-bottom: none !important;
        font-family: 'Inter', sans-serif !important;
        font-weight: 500 !important;
        font-size: 16px;
        backdrop-filter: blur(10px);
        transition: all 0.3s;
        display: inline-flex;
        align-items: center;
        gap: 8px;
      }

      .btn-secondary:hover {
        background: rgba(139,92,246,0.15);
        border-color: rgba(139,92,246,0.5) !important;
        transform: translateY(-2px);
        color: white !important;
      }

      /* Stats */
      .stats-row { display: flex; gap: 25px; align-items: center; justify-content: center; flex-wrap: wrap; }
      .stat-item { text-align: center; }
      .stat-number { font-family: 'Syne', sans-serif; font-size: 22px; font-weight: 700; background: linear-gradient(135deg, #c4b5fd, #818cf8); -webkit-background-clip: text; -webkit-text-fill-color: transparent; background-clip: text; }
      .stat-label { font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; color: rgba(100, 116, 139, 0.8); margin-top: 5px; }
      .stat-divider { width: 1px; height: 25px; background: rgba(148,163,184,0.2); }

      /* Features */
      .features-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; max-width: 1000px; margin: 80px auto 60px; padding: 0 40px; position: relative; z-index: 10; }
      .feature-card { background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.08); border-radius: 16px; padding: 25px; transition: all 0.3s; position: relative; overflow: hidden; }
      .feature-card::before { content: ''; position: absolute; top: 0; left: 0; right: 0; height: 1px; background: linear-gradient(90deg, transparent, rgba(139,92,246,0.5), transparent); }
      .feature-card:hover { background: rgba(139,92,246,0.05); border-color: rgba(139,92,246,0.3); transform: translateY(-4px); }
      .feature-icon { font-size: 24px; width: 45px; height: 45px; border-radius: 10px; background: rgba(139,92,246,0.15); display: flex; align-items: center; justify-content: center; margin-bottom: 12px; }
      .feature-title { font-family: 'Syne', sans-serif; font-size: 15px; font-weight: 600; color: #e2e8f0; margin-bottom: 8px; }
      .feature-desc { font-family: 'Inter', sans-serif; font-size: 13px; color: rgba(148,163,184,0.7); line-height: 1.6; }

      /* Fade at bottom */
      .bottom-fade { position: fixed; bottom: 0; left: 0; right: 0; height: 150px; background: linear-gradient(0deg, #030305 0%, transparent 100%); pointer-events: none; z-index: 5; }
    </style>

    <div class="landing-container">

      <div id="cursor-glow"></div>

      <div class="aura-bg">
        <div class="glow-outer"></div>
        <div class="glow-center"></div>
      </div>

      <div class="nav-bar">
        <a href="#" class="nav-logo">
          <div class="logo-icon">✦</div>
          <span class="logo-text">Taxara</span>
        </a>
        <ul class="nav-links">
          <li><a href="#">Features</a></li>
          <li><a href="#">Pricing</a></li>
          <li><a href="#">Docs</a></li>
          <li><a href="#">Blog</a></li>
        </ul>
        <a href="?page=dashboard" target="_self" class="nav-signin">Sign In →</a>
      </div>

      <div class="hero-section">
        <div class="badge">
          <span class="badge-dot"></span>
          Multimodal AI · Built for Tax Season 2026
        </div>
        <h1 class="hero-title">
          Next-Gen<br>Receipt Intelligence
        </h1>
        <p class="hero-subtitle">
          Advancing expense tracking with multimodal AI,<br>
          automated deductions & local tax rule compliance.
        </p>
        <div class="cta-buttons">
          <a href="?page=dashboard" target="_self" class="btn-primary">
            Start for Free
            <span>→</span>
          </a>
          <a href="#" class="btn-secondary">
            <span>▶</span>
            Watch Demo
          </a>
        </div>
        <div class="stats-row">
          <div class="stat-item"><div class="stat-number">98%</div><div class="stat-label">Scan Accuracy</div></div>
          <div class="stat-divider"></div>
          <div class="stat-item"><div class="stat-number">40K+</div><div class="stat-label">Receipts Processed</div></div>
          <div class="stat-divider"></div>
          <div class="stat-item"><div class="stat-number">12 min</div><div class="stat-label">Avg. Tax Save Find</div></div>
        </div>
      </div>

      <div class="features-grid">
        <div class="feature-card"><div class="feature-icon">🧾</div><div class="feature-title">Smart OCR Scanning</div><div class="feature-desc">Capture receipts via camera or upload. AI extracts line items instantly.</div></div>
        <div class="feature-card"><div class="feature-icon">🏛️</div><div class="feature-title">Local Tax Rules</div><div class="feature-desc">Automatically applies your country & state deduction rules to every expense.</div></div>
        <div class="feature-card"><div class="feature-icon">📊</div><div class="feature-title">Expense Analytics</div><div class="feature-desc">Real-time dashboards. Spot trends, anomalies & savings opportunities at a glance.</div></div>
        <div class="feature-card"><div class="feature-icon">🔒</div><div class="feature-title">Zero-Knowledge Storage</div><div class="feature-desc">Your financial data stays encrypted end-to-end. No plain-text ever stored.</div></div>
      </div>

      <div class="bottom-fade"></div>
    </div>
    """

    # Prevent Markdown rendering bugs caused by blank lines in the HTML string
    cleaned_html = re.sub(r'\n\s*\n', '\n', html_content)
    st.markdown(cleaned_html, unsafe_allow_html=True)

    # JavaScript: Cursor Glow interaction
    components.html("""
    <script>
        const doc = window.parent.document;
        const glow = doc.getElementById('cursor-glow');

        if (glow) {
            doc.addEventListener('mousemove', function(e) {
                glow.style.opacity = '1';
                glow.style.left = e.clientX + 'px';
                glow.style.top = e.clientY + 'px';
            });

            doc.addEventListener('mouseleave', function() {
                glow.style.opacity = '0';
            });
        }
    </script>
    """, height=0, width=0)
