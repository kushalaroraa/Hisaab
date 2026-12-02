import React from 'react';
import { Link } from 'react-router-dom';
import { ScanLine, Sparkles, ShieldCheck, FileSpreadsheet, ArrowRight, Camera, Languages } from 'lucide-react';
import { Logo } from '../components/common/Logo';

const MARQUEE = 'Paper in ✦ Hisaab sorted ✦ Scan · Check · Done ✦ ';

const STEPS = [
  { n: '01', title: 'Snap or upload', body: 'Drop a PDF, pick a photo, or use your phone camera.', bg: 'bg-blush-100', icon: Camera },
  { n: '02', title: 'We read it', body: 'Vendor, date, line items and taxes are pulled out automatically.', bg: 'bg-sky-100', icon: ScanLine },
  { n: '03', title: 'We double-check', body: 'Every total is re-added independently, and mismatches get flagged.', bg: 'bg-butter-100', icon: ShieldCheck },
  { n: '04', title: 'Export & relax', body: 'Reports and GST summaries, ready for your accountant.', bg: 'bg-sage-100', icon: FileSpreadsheet },
];

const FEATURES = [
  { title: 'Duplicate catcher', body: 'Same bill uploaded twice? We spot it before it hits your books.', emoji: '🪞' },
  { title: 'Math that checks out', body: 'Subtotals, tax and grand totals verified line by line.', emoji: '🧮' },
  { title: 'English & हिंदी', body: 'Use Hisaab in the language your business runs in.', emoji: '🗣️' },
];

export const LandingPage: React.FC = () => {
  return (
    <div className="min-h-screen overflow-x-hidden">
      {/* Nav */}
      <header className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
        <Link to="/" className="flex items-center gap-2">
          <Logo size="sm" />
          <span className="font-display font-extrabold text-xl tracking-tight">Hisaab</span>
        </Link>
        <nav className="flex items-center gap-2 sm:gap-3">
          <Link to="/login" className="px-4 py-2 text-sm font-semibold rounded-full hover:bg-white/70 transition">
            Sign in
          </Link>
          <Link to="/register" className="pop-btn px-4 sm:px-5 py-2 text-sm shadow-pop hover:bg-stone-700">
            Sign up
          </Link>
        </nav>
      </header>

      {/* Hero */}
      <section className="relative max-w-6xl mx-auto px-4 sm:px-6 pt-10 sm:pt-16 pb-14 text-center">
        <span aria-hidden className="absolute left-2 sm:left-10 top-10 text-3xl sm:text-5xl animate-floaty" style={{ ['--r' as any]: '-12deg' }}>⭐</span>
        <span aria-hidden className="absolute right-2 sm:right-12 top-24 text-3xl sm:text-5xl animate-floaty" style={{ ['--r' as any]: '12deg', animationDelay: '1s' }}>🧾</span>
        <span aria-hidden className="absolute left-[12%] bottom-6 text-2xl animate-floaty hidden sm:block" style={{ ['--r' as any]: '8deg', animationDelay: '2s' }}>✨</span>

        <span className="inline-flex items-center gap-1.5 text-[11px] font-mono font-bold uppercase tracking-widest bg-blush-200 border-2 border-ink px-3 py-1 rounded-full -rotate-2">
          <Sparkles className="w-3 h-3" /> Invoice assistant for small business
        </span>
        <h1 className="mt-6 font-display font-extrabold tracking-tight leading-[0.92] text-5xl sm:text-7xl lg:text-8xl">
          Paper in.<br />
          <span className="inline-block bg-butter-200 border-2 border-ink rounded-3xl px-4 -rotate-1 shadow-pop-lg mt-2">Hisaab sorted.</span>
        </h1>
        <p className="mt-6 max-w-xl mx-auto text-sm sm:text-base text-stone-600 leading-relaxed">
          Drop an invoice or snap a receipt. Hisaab reads it, checks the maths, flags duplicates and
          keeps everything organised, with no accounting degree required.
        </p>
        <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
          <Link to="/register" className="pop-btn bg-blush-400 !text-ink px-7 py-3 text-sm shadow-pop-lg hover:bg-blush-200">
            Get started, it's free <ArrowRight className="w-4 h-4" />
          </Link>
          <Link to="/login" className="px-7 py-3 text-sm font-semibold bg-white border-2 border-ink rounded-full shadow-pop-lg hover:bg-butter-100 transition">
            I have an account
          </Link>
        </div>
      </section>

      {/* Marquee */}
      <div className="marquee-strip" aria-hidden>
        <div className="marquee-track">
          {Array.from({ length: 10 }).map((_, i) => (
            <span key={i} className="px-4">{MARQUEE}</span>
          ))}
        </div>
      </div>

      {/* How it works */}
      <section className="max-w-6xl mx-auto px-4 sm:px-6 py-16 sm:py-20">
        <h2 className="font-display font-extrabold text-3xl sm:text-5xl tracking-tight text-center">How it works</h2>
        <div className="mt-10 grid sm:grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-5">
          {STEPS.map(({ n, title, body, bg, icon: Icon }) => (
            <div key={n} className={`${bg} rounded-3xl border-2 border-ink shadow-pop p-5`}>
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs font-bold text-ink/60">{n}</span>
                <span className="w-9 h-9 rounded-full bg-white border-2 border-ink flex items-center justify-center">
                  <Icon className="w-4 h-4" />
                </span>
              </div>
              <h3 className="mt-4 font-display font-extrabold text-xl leading-tight">{title}</h3>
              <p className="mt-1.5 text-sm text-ink/70 leading-relaxed">{body}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Features */}
      <section className="max-w-6xl mx-auto px-4 sm:px-6 pb-16 sm:pb-20">
        <div className="grid md:grid-cols-3 gap-4 sm:gap-5">
          {FEATURES.map((f) => (
            <div key={f.title} className="pop-card p-6">
              <div className="text-3xl">{f.emoji}</div>
              <h3 className="mt-3 font-display font-extrabold text-xl">{f.title}</h3>
              <p className="mt-1.5 text-sm text-stone-600 leading-relaxed">{f.body}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Closing CTA + dark footer */}
      <footer className="bg-ink text-white rounded-t-[2.5rem]">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 pt-14 pb-8">
          <div className="flex flex-col md:flex-row md:items-end md:justify-between gap-8">
            <div>
              <h2 className="font-display font-extrabold text-3xl sm:text-5xl tracking-tight leading-tight">
                Ready to sort<br />your hisaab?
              </h2>
              <div className="mt-6 flex flex-wrap gap-3">
                <Link to="/register" className="px-6 py-3 text-sm font-semibold bg-blush-400 text-ink rounded-full border-2 border-white hover:bg-blush-200 transition">
                  Create free account
                </Link>
                <Link to="/login" className="px-6 py-3 text-sm font-semibold rounded-full border-2 border-white/60 hover:bg-white/10 transition">
                  Sign in
                </Link>
              </div>
            </div>
            <div className="text-sm text-white/60 flex items-center gap-2">
              <Languages className="w-4 h-4" /> Available in English and हिंदी
            </div>
          </div>
          <div className="mt-12 font-display font-extrabold text-[22vw] sm:text-[12rem] leading-none tracking-tight text-white/90 select-none">
            hisaab.
          </div>
          <div className="mt-4 text-[11px] font-mono text-white/40">© {new Date().getFullYear()} Hisaab · Paper in. Hisab sorted.</div>
        </div>
      </footer>
    </div>
  );
};
