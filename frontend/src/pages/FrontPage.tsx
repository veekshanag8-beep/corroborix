import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowDown, ArrowRight, Check, CornerUpLeft, Menu, RotateCcw, ShieldCheck, Unplug, X } from 'lucide-react';
import { CountUp, Reveal, useCurrent } from '../components/common/Motion';
import { EvidenceCore } from '../components/front/EvidenceCore';
import { Logo } from '../components/layout/Sidebar';
import { cx } from '../utils/format';

const LINKS = [['break-it', 'Break it'], ['suspects', 'Suspects'], ['case-file', 'How it works'], ['gate', 'You decide']] as const;
const SECTIONS = LINKS.map(([id]) => id);

/* Everything about the sample case below is recorded in submission/approval_packages/textbook-pool-limit.json. */
type Grade = 'HIGH' | 'MEDIUM' | 'NONE';
const WITNESSES: { id: string; name: string; records: number; grade: Grade; result: string; note: string }[] = [
  { id: 'change-tracker', name: 'Change tracker', records: 2, grade: 'NONE', result: 'The answer falls', note: 'The cause could no longer be established. Corroborix marks this source as load-bearing, so you know what to double-check.' },
  { id: 'config-pipeline', name: 'Config pipeline', records: 8, grade: 'HIGH', result: 'Nothing changes', note: 'Same cause, same grade. The other witnesses are enough.' },
  { id: 'metrics-collector', name: 'Metrics collector', records: 36, grade: 'MEDIUM', result: 'It holds, but weaker', note: 'Same cause, confidence drops from HIGH to MEDIUM. 36 records were one witness.' },
  { id: 'orders-api', name: 'Service logs', records: 10, grade: 'MEDIUM', result: 'It holds, but weaker', note: 'Same cause, confidence drops from HIGH to MEDIUM.' },
];

const FACTS = [
  [82, 'incidents tested', 'practice and evaluation, all synthetic'],
  [9, 'failure classes', 'anything else is reported as unknown'],
  [20, 'reads at most', 'per investigation, 25 after a send-back'],
  [0, 'automatic changes', 'a person decides and applies the fix'],
] as const;

const SUSPECTS = [
  { id: 'H1', name: 'The pool limit was cut', status: 'Selected', tone: 'text-ok', text: 'chg-1042 changed database.max_connections on orders-api from 50 to 10.', why: 'Demand of about 22 fits the old limit of 50, but not the new limit of 10. The change came 60 seconds before the first failure.' },
  { id: 'H2', name: 'A retry setting changed', status: 'Ruled out', tone: 'text-danger', text: 'chg-1039 changed retry.max_attempts on notifications-worker from 3 to 5.', why: 'notifications-worker has no known link to orders-api, and this kind of change does not lead to this failure.' },
  { id: 'H3', name: 'There was more traffic', status: 'Unresolved', tone: 'text-warn', text: 'orders-api received more work than usual.', why: 'No measure of incoming work was retrieved. It stays open, and the report says what is missing.' },
];

const STEPS = [
  { title: 'Watch', text: 'Notices failures and lasting slowdowns, even while every run still succeeds.', label: 'Signal', value: '5 failure records, 1 abnormal metric' },
  { title: 'Investigate', text: 'Reads logs, metrics, traces and changes. Secrets are masked on the way in.', label: 'Evidence', value: '5 reads, 28 records kept' },
  { title: 'Diagnose', text: 'Compares every explanation and rejects the ones that fail a test.', label: 'Cause', value: 'max_connections cut from 50 to 10' },
  { title: 'Challenge', text: 'Takes one source away at a time and repeats the diagnosis.', label: 'Challenge', value: '3 of 4 removals survived' },
  { title: 'Plan', text: 'Prepares one specific fix with its risks, checks and rollback.', label: 'Fix', value: 'Set max_connections back to 50' },
  { title: 'Seal', text: 'Locks the package with SHA-256 and stops.', label: 'Status', value: 'Waiting for a person' },
];

const DECISIONS = [
  { id: 'Approve', Icon: Check, title: 'Approval recorded.', text: 'Your reason is stored with the exact package you read. Nothing on the live system moved. A person applies the fix.' },
  { id: 'Reject', Icon: X, title: 'Rejection recorded.', text: 'The proposal and your reason stay in the audit trail, so the next reader can see why it was turned down.' },
  { id: 'Send back', Icon: CornerUpLeft, title: 'Investigated again.', text: 'In this case a reviewer asked "Does this still hold without the metrics?" The cause stayed the same and the confidence dropped to MEDIUM.' },
];

function OpenConsole({ className }: { className?: string }) {
  return (
    <Link to="/overview" className={cx('front-shine group inline-flex items-center justify-center gap-2.5 rounded-full bg-accent font-semibold text-canvas transition hover:bg-accent-strong hover:shadow-[0_10px_34px_-10px_rgb(220_171_79/0.7)] active:scale-[0.98]', className)}>
      Open Investigation Console <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" aria-hidden />
    </Link>
  );
}

/** The public face of Corroborix. The console starts at /overview. */
export function FrontPage() {
  return (
    <div className="text-[16px]">
      <TopBar />
      <main>
        <Hero />
        <section aria-label="Corroborix in numbers" className="border-y border-line bg-sidebar">
          <ul className="mx-auto grid max-w-[1180px] grid-cols-2 lg:grid-cols-4">
            {FACTS.map(([n, label, note], i) => (
              <li key={label} className={cx('group border-line px-5 py-9 transition-colors hover:bg-surface', i % 2 === 1 && 'border-l', i > 1 && 'border-t lg:border-t-0', i === 2 && 'lg:border-l')}>
                <p className="text-[52px] leading-none text-accent ui-metric"><CountUp to={n} /></p>
                <p className="mt-3 font-display text-[16px] font-semibold">{label}</p>
                <p className="mt-1 text-[13px] text-faint transition-colors group-hover:text-muted">{note}</p>
              </li>
            ))}
          </ul>
        </section>
        <Suspects />
        <CaseFile />
        <Gate />
      </main>
      <footer className="border-t border-line py-7 text-center text-[13px] text-faint">Corroborix · Read-only by design · All demo incidents are synthetic</footer>
    </div>
  );
}

function TopBar() {
  const [menu, setMenu] = useState(false);
  const bar = useRef<HTMLDivElement>(null);
  const [moved, setMoved] = useState(false);
  const current = useCurrent(SECTIONS);
  useEffect(() => {
    const scroll = () => {
      const room = document.documentElement.scrollHeight - window.innerHeight;
      bar.current?.style.setProperty('transform', `scaleX(${room > 0 ? Math.min(1, window.scrollY / room) : 0})`);
      setMoved(window.scrollY > 24);
    };
    scroll();
    window.addEventListener('scroll', scroll, { passive: true });
    return () => window.removeEventListener('scroll', scroll);
  }, []);
  return (
    <header className="sticky top-0 z-30 h-0">
      <div ref={bar} className="absolute inset-x-0 top-0 h-[3px] origin-left scale-x-0 bg-accent" aria-hidden />
      <div className={cx('mx-auto w-[calc(100%-24px)] rounded-[28px] border transition-all duration-300', moved || menu ? 'max-w-[1020px] translate-y-3 border-line-strong bg-sidebar/90 shadow-2xl shadow-black backdrop-blur-md' : 'max-w-[1180px] translate-y-4 border-transparent')}>
        <div className="flex h-14 items-center gap-4 pl-4 pr-2">
          <Link to="/" aria-label="Corroborix front page" onClick={() => window.scrollTo?.({ top: 0 })}><Logo /></Link>
          <nav aria-label="Front page" className="ml-auto hidden items-center gap-1 lg:flex">
            {LINKS.map(([id, label]) => <a key={id} href={`#${id}`} aria-current={current === id ? 'true' : undefined} className={cx('rounded-full px-3.5 py-1.5 text-[14px] font-medium transition-colors', current === id ? 'bg-accent/14 text-accent' : 'text-muted hover:bg-raised hover:text-fg')}>{label}</a>)}
          </nav>
          <div className="ml-auto hidden sm:block lg:ml-2"><OpenConsole className="h-10 whitespace-nowrap px-5 text-[14px]" /></div>
          <button type="button" aria-label="Menu" aria-expanded={menu} onClick={() => setMenu(!menu)} className="ml-auto rounded-full p-2.5 transition-colors hover:bg-raised sm:ml-0 lg:hidden">
            {menu ? <X className="h-5 w-5" aria-hidden /> : <Menu className="h-5 w-5" aria-hidden />}
          </button>
        </div>
        {menu && (
          <nav aria-label="Front page menu" className="animate-fade-in border-t border-line px-5 py-2 lg:hidden">
            {LINKS.map(([id, label]) => <a key={id} href={`#${id}`} onClick={() => setMenu(false)} className="block py-2.5 font-medium text-muted hover:text-accent">{label}</a>)}
          </nav>
        )}
      </div>
    </header>
  );
}

const rise = (text: string, from: number) => text.split(' ').map((w, i) => <span key={i} className="front-word" style={{ animationDelay: `${(from + i) * 70}ms` }}>{w}&nbsp;</span>);

function Hero() {
  return (
    <section className="front-hero ui-spot overflow-hidden px-5 pb-20 pt-20">
      <div className="relative z-[1] mx-auto max-w-[1080px]">
        <EvidenceCore className="block h-[clamp(270px,44vh,430px)] w-full cursor-pointer" />
        <div className="mt-2 text-center">
          <h1 aria-label="Find the root cause. Then try to disprove it." className="font-display text-[38px] font-bold leading-[1.04] tracking-[-0.045em] sm:text-[56px] lg:text-[66px]">
            <span aria-hidden className="block">{rise('Find the root cause.', 0)}</span>
            <span aria-hidden className="block text-accent">{rise('Then try to disprove it.', 4)}</span>
          </h1>
          <p className="mx-auto mt-4 max-w-[68ch] text-[17px] leading-[1.7] text-muted">
            Most tools stop at the first good explanation. Corroborix takes its own evidence away, one source at a time, and shows you whether the answer still stands.
          </p>
          <div className="mt-6 flex flex-col items-center justify-center gap-3 sm:flex-row">
            <OpenConsole className="h-12 px-7" />
            <a href="#break-it" className="group inline-flex h-12 items-center gap-2 rounded-full border border-line-strong px-7 font-semibold transition-colors hover:border-accent hover:text-accent">Try to break a diagnosis <ArrowDown className="h-4 w-4 transition-transform group-hover:translate-y-0.5" aria-hidden /></a>
          </div>
        </div>
        <BreakIt />
      </div>
    </section>
  );
}

const TONE: Record<Grade, string> = { HIGH: 'var(--color-ok)', MEDIUM: 'var(--color-accent)', NONE: 'var(--color-danger)' };
const LEVEL: Record<Grade, number> = { HIGH: 3, MEDIUM: 2, NONE: 0 };

/** Remove one source and see the recorded result. Only one at a time, because that is what was tested. */
function BreakIt() {
  const [gone, setGone] = useState<string | null>(null);
  const hit = WITNESSES.find((w) => w.id === gone);
  const grade = hit?.grade ?? 'HIGH';
  return (
    <section id="break-it" aria-label="Break the diagnosis" className="mt-16 scroll-mt-24 rounded-3xl border border-line-strong bg-surface/85 p-5 shadow-2xl shadow-black backdrop-blur sm:p-8">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-display text-[22px] font-semibold tracking-[-0.02em]">Which witness does the answer depend on?</h2>
          <p className="mt-1 text-[14px] text-muted">Orders are failing. Four sources point to one cause. Remove one.</p>
        </div>
        <button type="button" onClick={() => setGone(null)} disabled={!gone} className="inline-flex h-9 items-center gap-2 rounded-full px-3.5 text-[13px] text-muted ring-1 ring-line-strong transition hover:text-accent hover:ring-accent disabled:opacity-0"><RotateCcw className="h-3.5 w-3.5" aria-hidden />Put it back</button>
      </div>
      <div className="grid items-stretch lg:grid-cols-[minmax(0,1fr)_110px_minmax(0,1.1fr)]">
        <ul className="grid auto-rows-fr gap-2.5">
          {WITNESSES.map((w) => {
            const out = gone === w.id;
            return (
              <li key={w.id}>
                <button type="button" aria-pressed={out} aria-label={`Remove ${w.name}`} onClick={() => setGone(out ? null : w.id)} className={cx('group flex h-full min-h-[66px] w-full items-center gap-4 rounded-xl border px-4 text-left transition duration-300', out ? 'border-dashed border-line-strong opacity-55 lg:-translate-x-2' : 'border-line bg-raised/60 hover:border-accent/70 hover:bg-raised lg:hover:translate-x-1')}>
                  <span className="w-9 text-right text-[24px] text-accent ui-metric">{w.records}</span>
                  <span className="min-w-0 flex-1"><span className={cx('block font-medium', out && 'line-through')}>{w.name}</span><span className="block text-[12.5px] text-faint">{w.records} records, one witness</span></span>
                  <span className={cx('flex items-center gap-1.5 text-[12.5px] transition-colors', out ? 'text-danger' : 'text-faint group-hover:text-accent')}><Unplug className="h-4 w-4" aria-hidden />{out ? 'Removed' : 'Remove'}</span>
                </button>
              </li>
            );
          })}
        </ul>
        <svg viewBox="0 0 100 400" preserveAspectRatio="none" className="hidden h-full w-full lg:block" aria-hidden>
          {WITNESSES.map((w, i) => {
            const d = `M0 ${50 + 100 * i} C55 ${50 + 100 * i} 45 200 100 200`;
            const out = gone === w.id;
            return <g key={w.id} fill="none" className="transition-opacity duration-300" opacity={out ? 0.25 : 1}><path d={d} stroke="var(--color-line-strong)" strokeWidth="1.5" strokeDasharray={out ? '3 6' : undefined} vectorEffect="non-scaling-stroke" />{!out && grade !== 'NONE' && <path d={d} stroke="var(--color-accent)" strokeWidth="3" strokeLinecap="round" vectorEffect="non-scaling-stroke" className="front-flow" style={{ animationDelay: `${i * -0.8}s` }} />}</g>;
          })}
        </svg>
        <div role="status" className="mt-4 flex flex-col justify-center rounded-2xl border p-6 transition-colors duration-500 lg:mt-0" style={{ borderColor: TONE[grade], background: `color-mix(in srgb, ${TONE[grade]} 7%, transparent)` }}>
          <div className="flex items-center gap-3">
            <span className="flex gap-1.5" aria-hidden>{[1, 2, 3].map((n) => <span key={n} className="h-2.5 w-9 rounded-full transition-colors duration-500" style={{ background: n <= LEVEL[grade] ? TONE[grade] : 'var(--color-line-strong)', transitionDelay: `${n * 60}ms` }} />)}</span>
            <span className="font-mono text-[13px] font-semibold" style={{ color: TONE[grade] }}>{grade === 'NONE' ? 'NO CAUSE NAMED' : `${grade} confidence`}</span>
          </div>
          <div key={gone ?? 'all'} className="animate-fade-in lg:min-h-[150px]">
            <p className="mt-5 font-display text-[25px] font-semibold leading-tight tracking-[-0.02em]">{hit?.result ?? 'A limit was cut from 50 to 10'}</p>
            <p className="mt-3 text-[15px] leading-relaxed text-muted">{hit?.note ?? 'orders-api needed about 22 database connections. All four witnesses are in place and the cause is named.'}</p>
          </div>
        </div>
      </div>
      <p className="mt-5 text-[12.5px] text-faint">Recorded results from the sample case textbook-pool-limit.</p>
    </section>
  );
}

function Suspects() {
  const [open, setOpen] = useState(0);
  return (
    <section id="suspects" className="mx-auto max-w-[1180px] scroll-mt-10 px-5 py-24" aria-labelledby="suspects-title">
      <Reveal className="max-w-[640px]">
        <h2 id="suspects-title" className="front-title">Three suspects. One fits the evidence.</h2>
        <p className="mt-4 text-[17px] leading-relaxed text-muted">Did it come first? Is it in the right place? Can it cause this? Would it have failed anyway? Every explanation faces the same four questions.</p>
      </Reveal>
      <Reveal className="mt-10 flex flex-col gap-3 lg:h-[350px] lg:flex-row" delay={80}>
        {SUSPECTS.map((s, i) => {
          const on = open === i;
          return (
            <button key={s.id} type="button" aria-expanded={on} onClick={() => setOpen(i)} onPointerEnter={(e) => e.pointerType === 'mouse' && setOpen(i)} onFocus={() => setOpen(i)} className={cx('ui-spot flex min-w-0 flex-col overflow-hidden rounded-2xl border p-6 text-left transition-[flex-grow,border-color,background-color] duration-500 ease-out lg:basis-0', on ? 'border-accent/60 bg-surface lg:grow-[2.4]' : 'border-line bg-sidebar lg:grow')}>
              <span className="flex w-full items-center justify-between gap-3"><span className="font-mono text-[13px] text-faint">{s.id}</span><span className={cx('whitespace-nowrap text-[13.5px] font-semibold', s.tone)}>{s.status}</span></span>
              <span className={cx('mt-5 font-display text-[23px] font-semibold leading-tight tracking-[-0.02em] transition-colors lg:mt-auto', !on && 'text-muted')}>{s.name}</span>
              <span className={cx('grid transition-[grid-template-rows,opacity] duration-500', on ? 'grid-rows-[1fr] opacity-100' : 'grid-rows-[0fr] opacity-0')} aria-hidden={!on}>
                <span className="overflow-hidden"><span className="block pt-4 text-[15px] leading-relaxed lg:w-[480px] lg:max-w-full">{s.text}</span><span className="block pt-2 text-[15px] leading-relaxed text-muted lg:w-[480px] lg:max-w-full">{s.why}</span></span>
              </span>
            </button>
          );
        })}
      </Reveal>
    </section>
  );
}

const STEP_IDS = STEPS.map((s) => `step-${s.title.toLowerCase()}`);

/** The report on the left fills in as the steps on the right scroll by. */
function CaseFile() {
  const current = useCurrent(STEP_IDS);
  const [at, setAt] = useState(0);
  useEffect(() => { if (current) setAt(STEP_IDS.indexOf(current)); }, [current]);
  return (
    <section id="case-file" className="border-y border-line bg-sidebar py-24" aria-labelledby="file-title">
      <div className="mx-auto max-w-[1180px] px-5">
        <Reveal className="max-w-[640px]"><h2 id="file-title" className="front-title">Scroll, and watch a case close itself. Almost.</h2><p className="mt-4 text-[17px] leading-relaxed text-muted">Six stages fill the report. The last line is always yours.</p></Reveal>
        <div className="mt-12 grid gap-16 lg:grid-cols-2">
          <div className="hidden lg:block">
            <div className="sticky top-[calc(50vh-215px)] rounded-2xl border border-line-strong bg-surface p-7 shadow-2xl shadow-black" aria-hidden>
              <div className="flex items-center justify-between border-b border-line pb-4"><span className="font-display text-[18px] font-semibold">orders-api</span><span className="font-mono text-[13px] text-accent">{at + 1} / 6</span></div>
              <div className="h-[3px] bg-line"><div className="h-full origin-left bg-accent transition-transform duration-500" style={{ transform: `scaleX(${(at + 1) / 6})` }} /></div>
              {STEPS.map((s, i) => (
                <div key={s.title} className={cx('grid grid-cols-[96px_1fr] items-center gap-4 border-b border-line py-[15px] text-[15px] transition-all duration-500 last:border-0 last:pb-0', i > at && 'opacity-25', i === at && 'text-accent')}>
                  <span className="text-[13px] text-faint">{s.label}</span>
                  <span className="relative block h-6"><span className={cx('absolute inset-y-1.5 left-0 w-4/5 rounded bg-raised transition-opacity duration-300', i <= at && 'opacity-0')} /><span className={cx('absolute inset-0 truncate transition duration-500', i > at && 'translate-y-2 opacity-0')}>{s.value}</span></span>
                </div>
              ))}
            </div>
          </div>
          <ol className="space-y-4 lg:space-y-0">
            {STEPS.map((s, i) => (
              <li key={s.title} id={STEP_IDS[i]} className={cx('rounded-2xl border border-line bg-surface p-6 transition-opacity duration-500 lg:flex lg:min-h-[46vh] lg:flex-col lg:justify-center lg:border-0 lg:bg-transparent lg:p-0', i !== at && 'lg:opacity-30')}>
                <h3 className="font-display text-[26px] font-semibold tracking-[-0.03em] lg:text-[40px]">{s.title}</h3>
                <p className="mt-2 max-w-[44ch] text-[16px] leading-relaxed text-muted lg:text-[18px]">{s.text}</p>
                <p className="mt-4 border-t border-line pt-3 text-[14px] text-accent lg:sr-only">{s.label}: {s.value}</p>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </section>
  );
}

function Gate() {
  const [pick, setPick] = useState<number | null>(null);
  const done = pick === null ? null : DECISIONS[pick];
  return (
    <section id="gate" className="front-gate scroll-mt-10 px-5 py-28 text-center" aria-labelledby="gate-title">
      <Reveal className="mx-auto max-w-[760px]">
        <h2 id="gate-title" className="front-title">It looks. You decide.</h2>
        <p className="mx-auto mt-4 max-w-[52ch] text-[17px] leading-relaxed text-muted">Live systems are read with HTTP GET only, and there is no code that can change them. Try the gate.</p>
        <div className="mt-9 grid gap-3 sm:grid-cols-3" role="group" aria-label="Try a decision">
          {DECISIONS.map(({ id, Icon }, i) => (
            <button key={id} type="button" aria-pressed={pick === i} onClick={() => setPick(i)} className={cx('group flex h-16 items-center justify-center gap-3 rounded-2xl border text-[17px] font-semibold transition duration-200 active:scale-[0.97]', pick === i ? 'border-accent bg-accent/14 text-accent' : 'border-line-strong bg-surface hover:-translate-y-1 hover:border-accent/70')}>
              <Icon className="h-5 w-5 transition-transform group-hover:scale-125" aria-hidden />{id}
            </button>
          ))}
        </div>
        <div role="status" className="mt-4 min-h-[156px] rounded-2xl border border-line bg-surface/80 p-6 text-left">
          <div key={pick} className="animate-fade-in">
            <p className="font-display text-[20px] font-semibold">{done?.title ?? 'Waiting for a person.'}</p>
            <p className="mt-2 text-[15px] leading-relaxed text-muted">{done?.text ?? 'The package is sealed. Corroborix has stopped and will not go further by itself.'}</p>
            <p className="mt-3 flex items-center gap-2 text-[13px] text-ok"><ShieldCheck className="h-4 w-4" aria-hidden />Systems changed by Corroborix: 0</p>
          </div>
        </div>
        <OpenConsole className="mt-10 h-13 px-8 text-[17px]" />
      </Reveal>
    </section>
  );
}
