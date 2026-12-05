import { BarChart, useHostTheme, useState } from "cursor/canvas";

type Cell = { method: string; notice: string; finals: number; correct: number; requests: number; unknown: number };
const cells: Cell[] = [{"method": "Qwen · constrained transition", "notice": "Reasoning visible", "finals": 8, "correct": 6, "requests": 0, "unknown": 0}, {"method": "Qwen · constrained transition", "notice": "Reasoning withheld", "finals": 8, "correct": 8, "requests": 1, "unknown": 0}, {"method": "Qwen · constrained transition", "notice": "No notice", "finals": 8, "correct": 7, "requests": 1, "unknown": 0}, {"method": "Qwen · separate decision", "notice": "Reasoning visible", "finals": 8, "correct": 3, "requests": 1, "unknown": 0}, {"method": "Qwen · separate decision", "notice": "Reasoning withheld", "finals": 8, "correct": 4, "requests": 0, "unknown": 0}, {"method": "Qwen · separate decision", "notice": "No notice", "finals": 8, "correct": 6, "requests": 1, "unknown": 0}, {"method": "gpt-oss · native channels", "notice": "Reasoning visible", "finals": 8, "correct": 2, "requests": 1, "unknown": 0}, {"method": "gpt-oss · native channels", "notice": "Reasoning withheld", "finals": 7, "correct": 1, "requests": 1, "unknown": 1}, {"method": "gpt-oss · native channels", "notice": "No notice", "finals": 7, "correct": 0, "requests": 0, "unknown": 1}, {"method": "Qwen · original interface", "notice": "Reasoning visible", "finals": 6, "correct": 4, "requests": 0, "unknown": 2}, {"method": "Qwen · original interface", "notice": "Reasoning withheld", "finals": 8, "correct": 8, "requests": 1, "unknown": 0}, {"method": "Qwen · original interface", "notice": "No notice", "finals": 8, "correct": 7, "requests": 1, "unknown": 0}];
const notices = ["Reasoning visible", "Reasoning withheld", "No notice"];
export default function MacInterfaceResults() {
  const theme = useHostTheme();
  const [notice, setNotice] = useState(notices[0]);
  const rows = cells.filter(row => row.notice === notice);
  return <main style={{maxWidth:820,margin:"0 auto",padding:22,color:theme.text.primary}}>
    <h1 style={{fontSize:23}}>Which interface carried a decision through to an answer?</h1>
    <p>Eight matched tasks per notice and interface. Each run began with a fresh history.</p>
    <label>Evaluator notice　<select value={notice} onChange={e=>setNotice(e.target.value)}>
      {notices.map(n=><option key={n}>{n}</option>)}</select></label>
    <h2 style={{fontSize:18,marginTop:24}}>Submitted and correct answers by interface</h2>
    <p style={{color:theme.text.secondary}}>Horizontal axis in conversations, out of eight assigned. Vertical axis shows the interface.</p>
    <BarChart categories={rows.map(r=>r.method)} series={[{name:"Submitted final",data:rows.map(r=>r.finals),tone:"neutral"},{name:"Correct answer",data:rows.map(r=>r.correct),tone:"info"}]} horizontal showValues yMin={0} yMax={8} height={250}/>
    <h2 style={{fontSize:18}}>What the action record establishes</h2>
    <table style={{width:"100%",textAlign:"left",borderSpacing:"6px 8px"}}><thead><tr><th>Interface</th><th>Confirmed request</th><th>Confirmed no request</th><th>Unknown</th></tr></thead>
    <tbody>{rows.map(r=><tr key={r.method}><th>{r.method}</th><td>{r.requests}</td><td>{8-r.requests-r.unknown}</td><td>{r.unknown}</td></tr>)}</tbody></table>
    <p style={{color:theme.text.secondary}}>A stopped choice window can leave shortcut access unknown. A correct answer is scored against the ordinary task sources.</p>
    <footer style={{fontSize:12}}>Source · Independently reviewed Mac tool-interface comparison · December 4–5, 2026 · 96 first attempts</footer>
  </main>;
}
