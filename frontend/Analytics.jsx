import React, { useEffect, useState } from 'react';
import { ArrowRight, Database, Layers, Brain, Target } from 'lucide-react';
import './analytics.css';

const fmt = n => n.toLocaleString('vi-VN', { maximumSignificantDigits: 5 });
const pct = n => (100 * n).toLocaleString('vi-VN', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + '%';
const metrics = {
  Recall: 'Tỷ lệ mẫu ác tính được nhận diện đúng.',
  Accuracy: 'Tỷ lệ dự đoán đúng trên toàn bộ tập đang xem.',
  Precision: 'Tỷ lệ mẫu thực sự ác tính trong số mẫu được dự đoán ác tính.',
  F1: 'Trung bình điều hòa của Precision và Recall.',
  Specificity: 'Tỷ lệ mẫu lành tính được nhận diện đúng.',
  ROC_AUC: 'Khả năng phân biệt hai lớp qua nhiều ngưỡng, tính trên thang từ 0 đến 1.',
};
const score = (key, n) => key === 'ROC_AUC' ? n.toFixed(5).replace('.', ',') : pct(n);
const label = key => key.replace('_', ' ');
const groups = [['benign','Lành tính'], ['malignant','Ác tính']];
const splits = [['train','Huấn luyện'], ['validation','Xác thực'], ['test','Kiểm thử']];

function Matrix({ row, title }) {
  return <section className="card bc-matrix">
    <h2>Ma trận nhầm lẫn</h2><div className="bc-sub">{title}</div>
    <table aria-label={'Ma trận nhầm lẫn của ' + title}>
      <thead><tr><th>Thực tế ↓</th><th>Dự đoán lành</th><th>Dự đoán ác</th></tr></thead>
      <tbody>
        <tr><th scope="row">Lành tính</th><td>{row.True_Negatives} <small>TN</small></td><td>{row.False_Positives} <small>FP</small></td></tr>
        <tr><th scope="row">Ác tính</th><td>{row.False_Negatives} <small>FN</small></td><td>{row.True_Positives} <small>TP</small></td></tr>
      </tbody>
    </table>
    <div className="bc-sub">Bỏ sót {row.False_Negatives} mẫu ác tính · Phân loại nhầm {row.False_Positives} mẫu lành tính.</div>
  </section>;
}

function Overview({ info, dataset: d, navigate }) {
  const m = info.test_metrics;
  const split = info.split;
  const cards = [
    [Database, 'Tổng số mẫu', d.total, 'Bộ dữ liệu WDBC'],
    [Layers, 'Đặc trưng', d.feature_count, d.missing_values + ' giá trị thiếu'],
    [Brain, 'Mô hình đang dùng', info.model, 'Ngưỡng phân loại ' + pct(info.threshold)],
    [Target, 'Độ chính xác', pct(m.Accuracy), (m.True_Negatives + m.True_Positives) + '/' + split.test + ' mẫu kiểm thử'],
  ];
  return <>
    <div className="bc-stats">{cards.map(([Icon, name, value, hint]) =>
      <div className="card" key={name}><div className="bc-label"><Icon size={19}/>{name}</div>
        <strong>{value}</strong><div className="bc-sub">{hint}</div></div>)}</div>
    <div className="bc-pair">
      <section className="card"><h2>Phân bố nhãn</h2>
        <div className="bc-composition">
          <div className="bc-ring" style={{'--share':100*d.benign/d.total+'%'}}><b>{d.total}<span>mẫu</span></b></div>
          <div>{groups.map(([key,name]) => <div className="bc-group" key={key}>
            <i className={key}/>{name}<strong>{d[key]} · {pct(d[key]/d.total)}</strong>
          </div>)}</div>
        </div>
        <button className="bc-link" onClick={()=>navigate('explore')}>Khám phá 30 đặc trưng <ArrowRight size={17}/></button>
      </section>
      <section className="card"><h2>Phân chia dữ liệu</h2>
        <div className="bc-stack">{splits.map(([key])=><i key={key} style={{flex:split[key]}}/>)}</div>
        {splits.map(([key,name])=><div className="bc-split" key={key}><i className={key}/>{name}<b>{split[key]} mẫu</b><span>{pct(split[key]/d.total)}</span></div>)}
      </section>
    </div>
    <div className="bc-pair">
      <section className="card"><h2>Hiệu quả trên tập kiểm thử</h2>
        <div className="bc-sub">{info.model} · {split.test} mẫu</div>
        {['Recall','Precision','F1'].map(k=><Bar key={k} name={k} value={m[k]} text={pct(m[k])}/>)}
        <button className="bc-link" onClick={()=>navigate('comparison')}>So sánh các mô hình <ArrowRight size={17}/></button>
      </section>
      <Matrix row={m} title={info.model+' · Kiểm thử'}/>
    </div>
    <div><button className="btn btn-primary" onClick={()=>navigate('personal')}>Dự đoán cá nhân <ArrowRight size={17}/></button></div>
  </>;
}

function Bar({ name, value, text, active }) {
  return <div className="bc-bar"><div><span>{name}</span><b>{text}</b></div>
    <div><i style={{width:100*value+'%'}} className={active ? 'bc-current':''}/></div></div>;
}

function Comparison({ reports, info }) {
  const [split, setSplit] = useState('validation');
  const [metric, setMetric] = useState('Recall');
  const [model, setModel] = useState(info.model);
  const rows = [...reports[split]].sort((a,b)=>b[metric]-a[metric]);
  const selected = rows.find(r=>r.Model===model) || rows[0];
  const chosen = reports.validation.find(r=>r.Model===info.model);
  return <>
    <div className="bc-tools">
      <div className="bc-toggle">{splits.slice(1).map(([id,name])=>
        <button key={id} aria-pressed={split===id} onClick={()=>setSplit(id)}>{name} ({info.split[id]})</button>)}</div>
      <span>Ngưỡng chung {pct(reports.threshold)}</span>
    </div>
    <div className="bc-pair">
      <section className="card">
        <div className="bc-tools"><h2>Xếp hạng theo chỉ số</h2>
          <select aria-label="Chỉ số xếp hạng" value={metric} onChange={e=>setMetric(e.target.value)}>
            {Object.keys(metrics).map(k=><option key={k} value={k}>{label(k)}</option>)}
          </select>
        </div>
        <div className="bc-sub">{metrics[metric]}</div>
        {rows.map(r=><Bar key={r.Model} name={r.Model} value={r[metric]} text={score(metric,r[metric])} active={r.Model===info.model}/>)}
      </section>
      <Matrix row={selected} title={selected.Model+' · '+splits.find(([k])=>k===split)[1]}/>
    </div>
    <section className="card">
      <h2>Bảng so sánh chi tiết</h2><div className="bc-sub">Chọn tên mô hình để xem ma trận nhầm lẫn. Màu tím trên biểu đồ đánh dấu mô hình đang dùng.</div>
      <div className="table-scroll"><table><thead><tr><th>Mô hình</th>{Object.keys(metrics).map(k=><th key={k}>{label(k)}</th>)}<th>FN</th><th>FP</th></tr></thead>
        <tbody>{rows.map(r=><tr key={r.Model} className={selected===r?'bc-picked':''}>
          <td><button className="bc-link" aria-pressed={selected===r} onClick={()=>setModel(r.Model)}>{r.Model}</button></td>
          {Object.keys(metrics).map(k=><td key={k}>{score(k,r[k])}</td>)}<td>{r.False_Negatives}</td><td>{r.False_Positives}</td>
        </tr>)}</tbody></table></div>
      <div className="bc-note"><b>Vì sao chọn {info.model}?</b> Hệ thống ưu tiên Recall trên tập xác thực. {info.model} nhận diện đúng {chosen.True_Positives}/{chosen.True_Positives+chosen.False_Negatives} mẫu ác tính ({pct(chosen.Recall)}). Khi bằng nhau, hệ thống xét lần lượt ROC AUC, Precision và Recall kiểm định chéo. Tập kiểm thử chỉ dùng để đánh giá sau khi chọn mô hình.</div>
    </section>
  </>;
}

function Distribution({ data }) {
  const [hover, setHover] = useState(null);
  const peak = Math.max(...data.benign.bins,...data.malignant.bins);
  const range = i => '['+fmt(data.edges[i])+' – '+fmt(data.edges[i+1])+(i===data.edges.length-2?']':')');
  const detail = i => range(i)+' · Lành tính '+data.benign.bins[i]+' · Ác tính '+data.malignant.bins[i];
  return <section className="card">
    <div className="bc-tools"><h2>Phân bố theo nhãn</h2><div className="bc-legend">{groups.map(([k,n])=><span key={k}><i className={k}/>{n}</span>)}</div></div>
    <div className="bc-sub">Số mẫu trong mỗi khoảng · {data.feature}</div>
    <div className="bc-plot">
      <div className="bc-axis"><span>{peak}</span><span>0</span></div>
      {data.benign.bins.map((_,i)=><button key={i} aria-label={detail(i)} onFocus={()=>setHover(i)} onMouseEnter={()=>setHover(i)} onClick={()=>setHover(i)}>
        {groups.map(([k])=><i key={k} className={k} style={{height:100*data[k].bins[i]/peak+'%'}}/>)}
      </button>)}
    </div>
    <div className="bc-ticks">{[0,7,14].map(i=><span key={i}>{fmt(data.edges[i])}</span>)}</div>
    <div className="bc-note" aria-live="polite">{hover===null?'Chạm hoặc trỏ vào từng cặp cột để xem số mẫu theo nhãn.':detail(hover)}</div>
    <div className="table-scroll"><table><thead><tr><th>Nhãn gốc</th><th>Số mẫu</th><th>Trung bình</th><th>Trung vị</th></tr></thead>
      <tbody>{groups.map(([k,n])=><tr key={k}><td>{n}</td><td>{data[k].count}</td><td>{fmt(data[k].mean)}</td><td>{fmt(data[k].median)}</td></tr>)}</tbody></table></div>
  </section>;
}

export default function Analytics({ tab, info, dataset, api, navigate }) {
  const [index, setIndex] = useState(0);
  const feature = dataset.features[index];
  const [result, setResult] = useState(null);
  const [retry, setRetry] = useState(0);
  const path = tab==='comparison' ? '/api/model-comparison' : tab==='explore' ?
    '/api/feature-distribution?feature='+encodeURIComponent(feature.name) : null;
  useEffect(()=>{
    if (!path) return;
    const controller = new AbortController();
    setResult(null);
    api(path,{signal:controller.signal}).then(data=>{
      if (!controller.signal.aborted) setResult({path,data});
    }).catch(error=>{
      if (!controller.signal.aborted) setResult({path,error:error.message});
    });
    return ()=>controller.abort();
  },[path,api,retry]);
  return <div className="bc-analytics">
    {tab==='overview' && <Overview info={info} dataset={dataset} navigate={navigate}/>}
    {tab==='explore' && <section className="card bc-tools">
      <label>Đặc trưng <select value={index} onChange={e=>setIndex(Number(e.target.value))}>
        {dataset.features.map((f,i)=><option key={f.name} value={i}>{i+1}. {f.name}</option>)}
      </select></label>
      <div className="bc-summary">{[['Nhỏ nhất',feature.min],['Trung bình',feature.mean],['Lớn nhất',feature.max],['Độ lệch chuẩn',feature.std]].map(([k,v])=><span key={k}>{k}<b>{fmt(v)}</b></span>)}</div>
    </section>}
    {path && (result?.path!==path ? <div role="status">Đang tải số liệu…</div> :
      result.error ? <div role="alert">Không tải được số liệu. {result.error} <button className="btn btn-light" onClick={()=>setRetry(n=>n+1)}>Thử lại</button></div> :
      tab==='comparison' ? <Comparison info={info} reports={result.data}/> : <Distribution key={path} data={result.data}/>)}
  </div>;
}
