"""Custom CSS and visual styling for the Drone Security Analyst SOC Dashboard."""

SOC_CSS = """
<style>
    /* Global layout & typography */
    .stApp {
        background-color: #0b111a;
        color: #e6edf3;
    }
    [data-testid="stSidebar"] {
        background-color: #111927;
        border-right: 1px solid #1e2a3a;
    }
    h1, h2, h3, h4 {
        color: #f0f6fc !important;
        letter-spacing: -0.01em;
    }
    .soc-header-banner {
        background: linear-gradient(135deg, #102033 0%, #162a42 55%, #0f1c2e 100%);
        border: 1px solid #243b55;
        border-left: 4px solid #38bdf8;
        border-radius: 10px;
        padding: 16px 20px;
        margin-bottom: 18px;
    }
    .soc-header-title {
        font-size: 1.35rem;
        font-weight: 700;
        color: #f8fafc;
        margin: 0 0 4px 0;
    }
    .soc-header-sub {
        font-size: 0.90rem;
        color: #94a3b8;
        margin: 0;
    }
    .kpi-card {
        background-color: #131c2b;
        border: 1px solid #1f2d40;
        border-radius: 10px;
        padding: 14px 16px;
        margin-bottom: 10px;
    }
    .kpi-label {
        font-size: 0.78rem;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #94a3b8;
        margin-bottom: 4px;
    }
    .kpi-value {
        font-size: 1.65rem;
        font-weight: 700;
        color: #f8fafc;
        line-height: 1.2;
    }
    .kpi-delta {
        font-size: 0.78rem;
        color: #38bdf8;
        margin-top: 4px;
    }
    .summary-callout {
        background: rgba(56, 189, 248, 0.08);
        border: 1px solid rgba(56, 189, 248, 0.35);
        border-left: 4px solid #38bdf8;
        border-radius: 8px;
        padding: 14px 18px;
        margin: 12px 0 18px 0;
        color: #e2e8f0;
        font-size: 0.98rem;
        line-height: 1.5;
    }
    .badge {
        display: inline-block;
        padding: 2px 9px;
        border-radius: 999px;
        font-size: 0.74rem;
        font-weight: 600;
        letter-spacing: 0.04em;
        text-transform: uppercase;
    }
    .badge-critical { background: rgba(239, 68, 68, 0.22); color: #fca5a5; border: 1px solid #ef4444; }
    .badge-high     { background: rgba(249, 115, 22, 0.22); color: #fdba74; border: 1px solid #f97316; }
    .badge-medium   { background: rgba(234, 179, 8, 0.20); color: #fde047; border: 1px solid #eab308; }
    .badge-low      { background: rgba(34, 197, 94, 0.20); color: #86efac; border: 1px solid #22c55e; }
    .badge-sim      { background: rgba(99, 102, 241, 0.22); color: #c7d2fe; border: 1px solid #6366f1; }
    .badge-vlm      { background: rgba(20, 184, 166, 0.22); color: #5eead4; border: 1px solid #14b8a6; }
    .badge-cv       { background: rgba(148, 163, 184, 0.20); color: #cbd5e1; border: 1px solid #64748b; }
    .frame-card {
        background-color: #131c2b;
        border: 1px solid #223045;
        border-radius: 10px;
        padding: 12px;
        margin-bottom: 12px;
    }
</style>
"""
