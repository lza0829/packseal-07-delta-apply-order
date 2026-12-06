import React, { useCallback, useEffect, useState } from 'react'

const PAGES = ["装情笺", "求解簿", "暂存匣", "解包阶", "装册本", "文件账", "回滚楔", "叠序簿", "叠层册", "装核对"]
const LIST_MAP = {
  求解簿: '求解簿',
  暂存匣: '暂存匣',
  解包阶: '解包阶',
  装册本: '装册本',
  文件账: '文件账',
  回滚楔: '回滚楔',
  叠序簿: '叠序簿',
  叠层册: '叠层册',
  装核对: null,
  装情笺: null,
}

function 读错(err) {
  let raw = err?.message || String(err || '')
  if (raw.startsWith('Error: ')) raw = raw.slice(7)
  try {
    const j = JSON.parse(raw)
    const d = j.detail
    if (typeof d === 'string') {
      if (d === 'Not Found') return '接口不存在或路径写错了'
      return d
    }
    if (Array.isArray(d) && d[0]?.msg) return d.map((x) => x.msg).join('；')
    if (j.错码) return String(j.错码)
  } catch (_) { /* 非 JSON */ }
  if (/not found/i.test(raw)) return '接口不存在或路径写错了'
  return raw || '请求失败'
}

async function api(path, opts) {
  const r = await fetch(path, {
    headers: { 'Content-Type': 'application/json' },
    ...opts,
  })
  if (!r.ok) throw new Error(await r.text())
  return r.json()
}

function 回执文案(path, r) {
  if (!r || typeof r !== 'object') return String(r)
  if (r.ok === false) return `未成：${r.错码 || '未知原因'}`
  if (path.includes('清场归零')) return '台面已卸净。装册与文件账归空。'
  if (path.includes('求解一撮')) {
    const bag = (r.闭包 || []).join('、')
    return `闭包 ${r.求解号 || ''} 已齐：${bag || '—'}`
  }
  if (path.includes('落入暂存')) return `已入匣 ${(r.行 || []).length} 件。`
  if (path.includes('推进解包')) return `解包阶爬到 ${r.进度 ?? '—'}。`
  if (path.includes('提交装册')) return `已落册入账。楔号 ${r.楔号 || '—'}。`
  if (path.includes('半截提交')) return '已打脏半票，装核对会未齐。'
  if (path.includes('叠序声明')) return `已声明 ${(r.行 || []).map((x) => `${x.包号}阈${x.声明阈}`).join('、')}，已落序从 0 起。`
  if (path.includes('塞增量层')) {
    if (r.ok === false) return `未成：${r.错码}`
    return `落层成：${r.包号} 第 ${r.叠阈号} 层，证 ${r.叠序证}，已落序 ${r.已落序}。`
  }
  if (path.includes('叠序证半写')) return `已注入半写残票 ${r.叠序证 || ''}：叠序簿不进序，重启不假齐。`
  if (path.includes('叠序回空')) return `残票已清 ${r.清残票 ?? 0} 张，已落序归零，可按序重落。`
  return '操作完成。'
}

export default function App() {
  const [page, setPage] = useState('装情笺')
  const [概, set概] = useState(null)
  const [rows, setRows] = useState([])
  const [核, set核] = useState(null)
  const [msg, setMsg] = useState('')
  const [bad, setBad] = useState(false)
  const [deltaForm, setDeltaForm] = useState({ 包号: '包丁', 叠阈号: 1, 版本: '2.0.1' })
  const [叠灯, set叠灯] = useState({ 叠序簿: [], 叠层册: [], 残票数: 0 })

  const refresh = useCallback(async () => {
    const g = await api('/api/情概况')
    set概(g)
    if (page === '装情笺') {
      // 装情笺先露叠序证：层灯只认真票，残票点红，绝不跳序画齐
      set叠灯(await api('/api/导出已落序'))
      setRows([])
      set核(null)
    } else if (page === '装核对') {
      set核(await api('/api/装核对'))
      setRows([])
    } else if (LIST_MAP[page]) {
      setRows(await api('/api/列表/' + LIST_MAP[page]))
      set核(null)
    } else {
      setRows([])
      set核(null)
    }
  }, [page])

  useEffect(() => {
    refresh()
      .then(() => { setBad(false) })
      .catch((e) => { setBad(true); setMsg(读错(e)) })
  }, [refresh])

  async function act(path, body) {
    setMsg('')
    setBad(false)
    try {
      const r = await api(path, { method: 'POST', body: body ? JSON.stringify(body) : undefined })
      setMsg(回执文案(path, r))
      await refresh()
    } catch (e) {
      setBad(true)
      setMsg(读错(e))
    }
  }

  const cols = rows[0] ? Object.keys(rows[0]) : []

  return (
    <div className="shell">
      <header className="mast">
        <div className="brand">
          <h1>装封</h1>
          <p>求解闭包 → 暂存解包 → 装册与文件账同票</p>
        </div>
        <nav className="rail" aria-label="装封导航">
          {PAGES.map((p) => (
            <button
              key={p}
              type="button"
              className={page === p ? 'on' : ''}
              onClick={() => setPage(p)}
            >
              {p}
            </button>
          ))}
        </nav>
      </header>

      <div className="layout">
        <aside className="meters" aria-label="装情概览">
          <div><em>{概?.求解齐 ?? '—'}</em><span>求解齐</span></div>
          <div><em>{概?.暂存在 ?? '—'}</em><span>暂存在</span></div>
          <div><em>{概?.装册活 ?? '—'}</em><span>装册活</span></div>
          <div className={概?.叠序残票 ? 'danger' : ''}>
            <em>{概?.叠层活 ?? '—'}</em>
            <span>叠层活</span>
          </div>
          <div className={概?.叠序残票 ? 'danger' : ''}>
            <em>{概?.叠序残票 ? `残${概.叠序残票}` : '净'}</em>
            <span>叠序证</span>
          </div>
          <div className={概?.半截脏 ? 'danger' : ''}>
            <em>{概?.半截脏 ? '脏' : '净'}</em>
            <span>半截票</span>
          </div>
        </aside>

        <main className="stage">
          {page === '装情笺' && (
            <section>
              <header className="stage-head">
                <h2>装情笺</h2>
                <p className="hint">闭包齐后入匣，再爬解包阶，最后落册；打脏半票会让装核对未齐。</p>
              </header>
              <div className="ops">
                <button type="button" className="op" onClick={() => act('/api/清场归零')}>
                  <span className="op-k">01</span>
                  <span className="op-t">卸净台面</span>
                </button>
                <button type="button" className="op" onClick={() => act('/api/求解一撮', { 目标包: '包甲' })}>
                  <span className="op-k">02</span>
                  <span className="op-t">闭包一撮</span>
                </button>
                <button type="button" className="op" onClick={() => act('/api/落入暂存')}>
                  <span className="op-k">03</span>
                  <span className="op-t">入匣暂存</span>
                </button>
                <button type="button" className="op" onClick={() => act('/api/推进解包')}>
                  <span className="op-k">04</span>
                  <span className="op-t">爬解包阶</span>
                </button>
                <button type="button" className="op primary" onClick={() => act('/api/提交装册')}>
                  <span className="op-k">05</span>
                  <span className="op-t">落册入账</span>
                </button>
                <button type="button" className="op risk" onClick={() => act('/api/半截提交')}>
                  <span className="op-k">!!</span>
                  <span className="op-t">打脏半票</span>
                </button>
              </div>

              <header className="stage-head delta-head">
                <h3>增量叠层序</h3>
                <p className="hint">独立叠序簿持证，按声明阈逐层落；跳序落册一律红，叠层与证同票成败。</p>
              </header>

              <div className="lamps" aria-label="叠序层灯">
                {叠灯.叠序簿.length === 0 && <p className="empty">暂无叠序声明。</p>}
                {叠灯.叠序簿.map((b) => {
                  const 活层 = 叠灯.叠层册
                    .filter((t) => t.包号 === b.包号 && t.态 === '活')
                    .map((t) => t.叠阈号)
                  const 残 = 叠灯.叠层册.filter((t) => t.包号 === b.包号 && t.态 === '残票')
                  return (
                    <div className="lamp-row" key={b.包号}>
                      <span className="lamp-pack">{b.包号}</span>
                      <span className="lamp-cells">
                        {Array.from({ length: b.声明阈 }, (_, i) => i + 1).map((n) => {
                          // 只认真票：仅 1..已落序 连续前缀点亮，禁止跳序画齐
                          const 亮 = n <= b.已落序 && 活层.includes(n)
                          return <i key={n} className={亮 ? 'cell on' : 'cell'}>{n}</i>
                        })}
                        {残.map((t) => (
                          <i key={`r${t.叠序证}`} className="cell torn" title={`残票 ${t.叠序证}`}>残</i>
                        ))}
                      </span>
                      <span className="lamp-meta">已落序 {b.已落序}/{b.声明阈}</span>
                    </div>
                  )
                })}
              </div>

              <div className="delta-form">
                <label>包号
                  <input value={deltaForm.包号} onChange={(e) => setDeltaForm({ ...deltaForm, 包号: e.target.value })} />
                </label>
                <label>叠阈号
                  <input type="number" min={1} value={deltaForm.叠阈号}
                    onChange={(e) => setDeltaForm({ ...deltaForm, 叠阈号: Number(e.target.value) })} />
                </label>
                <label>版本
                  <input value={deltaForm.版本} onChange={(e) => setDeltaForm({ ...deltaForm, 版本: e.target.value })} />
                </label>
                <button type="button" className="op primary"
                  onClick={() => act('/api/塞增量层', deltaForm)}>
                  <span className="op-k">叠</span><span className="op-t">塞增量层</span>
                </button>
                <button type="button" className="op"
                  onClick={() => act('/api/叠序声明', { 声明: [{ 包号: deltaForm.包号, 声明阈: Number(deltaForm.叠阈号) }] })}>
                  <span className="op-k">证</span><span className="op-t">叠序声明</span>
                </button>
                <button type="button" className="op risk"
                  onClick={() => act('/api/叠序证半写', deltaForm)}>
                  <span className="op-k">!!</span><span className="op-t">叠序证半写</span>
                </button>
                <button type="button" className="op"
                  onClick={() => act('/api/叠序回空', { 包号: deltaForm.包号 })}>
                  <span className="op-k">空</span><span className="op-t">叠序回空</span>
                </button>
              </div>
            </section>
          )}

          {LIST_MAP[page] && (
            <section>
              <header className="stage-head"><h2>{page}</h2></header>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>{cols.map((c) => <th key={c}>{c}</th>)}</tr>
                  </thead>
                  <tbody>
                    {rows.map((r, i) => (
                      <tr key={i}>{cols.map((c) => <td key={c}>{String(r[c] ?? '')}</td>)}</tr>
                    ))}
                  </tbody>
                </table>
                {!rows.length && <p className="empty">暂无行。</p>}
              </div>
            </section>
          )}

          {page === '装核对' && 核 && (
            <section>
              <header className="stage-head"><h2>装核对</h2></header>
              <div className={`attest ${核.核对位 === '通过' ? 'ok' : 'bad'}`}>
                <b>{核.核对位}</b>
                <span>求解齐 {核.求解齐} · 暂存在 {核.暂存在} · 装册活 {核.装册活} · 文件挂 {核.文件挂}</span>
              </div>

              <header className="stage-head delta-head">
                <h3>叠序对拍</h3>
                <p className="hint">权威轴（叠序簿）与装册本咬合：包号 · 叠序证有无 · 已落序 · 册摘要；拧花点红。</p>
              </header>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>包号</th><th>叠序证</th><th>已落序</th><th>声明阈</th><th>残票</th><th>册摘要</th><th>对拍位</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(核.叠序对拍 || []).map((x) => (
                      <tr key={x.包号}>
                        <td>{x.包号}</td>
                        <td>{x.叠序证有无}</td>
                        <td>{x.已落序}</td>
                        <td>{x.声明阈}</td>
                        <td className={x.残票 ? 'risk-txt' : ''}>{x.残票}</td>
                        <td className="digest">{x.册摘要 || '—'}</td>
                        <td><span className={`tag ${x.对拍位 === '合' ? 'tag-ok' : 'tag-bad'}`}>{x.对拍位}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {!(核.叠序对拍 || []).length && <p className="empty">暂无叠序声明。</p>}
              </div>
            </section>
          )}

          {msg && <p className={`toast ${bad ? 'err' : ''}`}>{msg}</p>}
        </main>
      </div>
    </div>
  )
}
