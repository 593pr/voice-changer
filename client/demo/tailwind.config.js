/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./src/**/*.{ts,tsx}", "./public/index.html"],
  theme: {
    extend: {
      colors: {
        surface: {
          900: "#0b0a08",
          800: "#11100e",
          700: "#1a1714",
          600: "#24211c",
          500: "#2e2a24",
        },
        accent: {
          DEFAULT: "#d4992e",
          glow: "#f0b840",
          dim: "#8a6318",
          bg: "rgba(212,153,46,0.08)",
        },
        danger: {
          DEFAULT: "#c44b3c",
          glow: "#e06050",
        },
        meter: {
          green: "#7a9a5c",
          yellow: "#c4a040",
          red: "#c44b3c",
        },
        muted: "#a89878",
        "text-dim": "#7a7058",
        "text-soft": "#d4c8b0",
      },
      fontFamily: {
        display: ['"Rajdhani"', "sans-serif"],
        body: ['"Exo 2"', "sans-serif"],
        mono: ['"JetBrains Mono"', '"Fira Code"', "monospace"],
      },
      borderRadius: {
        sm: "6px",
        DEFAULT: "8px",
        md: "10px",
        lg: "14px",
        xl: "18px",
        "2xl": "24px",
        "3xl": "32px",
        full: "9999px",
      },
      animation: {
        "vu-pulse": "vuPulse 1.2s ease-in-out infinite",
        "scan-line": "scanLine 8s linear infinite",
        "mechanical-press": "mechanicalPress 0.15s ease-out",
        "led-breathe": "ledBreathe 2s ease-in-out infinite",
        "fade-up": "fadeUp 0.5s ease-out both",
        "signal-flow": "signalFlow 1.5s linear infinite",
        "gauge-swing": "gaugeSwing 3s ease-in-out infinite",
      },
      keyframes: {
        vuPulse: {
          "0%, 100%": { opacity: "1" },
          "50%": { opacity: "0.6" },
        },
        scanLine: {
          "0%": { transform: "translateY(0)" },
          "100%": { transform: "translateY(100vh)" },
        },
        mechanicalPress: {
          "0%": { transform: "scale(1)" },
          "50%": { transform: "scale(0.94)" },
          "100%": { transform: "scale(1)" },
        },
        ledBreathe: {
          "0%, 100%": { boxShadow: "0 0 4px rgba(212,153,46,0.4)" },
          "50%": { boxShadow: "0 0 12px rgba(212,153,46,0.9)" },
        },
        fadeUp: {
          from: { opacity: "0", transform: "translateY(12px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
        signalFlow: {
          "0%": { backgroundPosition: "0% 50%" },
          "100%": { backgroundPosition: "200% 50%" },
        },
        gaugeSwing: {
          "0%, 100%": { transform: "rotate(-3deg)" },
          "50%": { transform: "rotate(3deg)" },
        },
      },
      boxShadow: {
        "amber-sm": "0 0 8px rgba(212,153,46,0.2)",
        amber: "0 0 20px rgba(212,153,46,0.3)",
        "amber-lg": "0 0 40px rgba(212,153,46,0.4)",
        "inner-panel": "inset 0 1px 0 rgba(255,255,255,0.03), inset 0 -1px 0 rgba(0,0,0,0.3)",
        "rack-bezel": "inset 0 0 0 1px rgba(255,255,255,0.04), 0 2px 8px rgba(0,0,0,0.5)",
      },
      backgroundImage: {
        "noise": "url(\"data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='0.03'/%3E%3C/svg%3E\")",
        "metal-brushed": "linear-gradient(180deg, rgba(255,255,255,0.02) 0%, transparent 50%, rgba(0,0,0,0.1) 100%)",
        "vu-gradient": "linear-gradient(90deg, #7a9a5c 0%, #7a9a5c 70%, #c4a040 70%, #c4a040 90%, #c44b3c 90%, #c44b3c 100%)",
        "signal-stripe": "repeating-linear-gradient(90deg, transparent, transparent 3px, rgba(212,153,46,0.06) 3px, rgba(212,153,46,0.06) 4px)",
      },
    },
  },
  plugins: [],
};
