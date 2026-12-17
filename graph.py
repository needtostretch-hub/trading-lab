def plot(rows):
 values=[100]+[v for r in rows for v in r[1:]]
 lo,hi=min(values)-1,max(values)+1
 y=lambda v:245-195*(v-lo)/(hi-lo)
 out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 850 285" font-family="sans-serif" font-size="15"><rect width="850" height="285" rx="14" fill="#10283b"/>']
 for i in range(5):
  v=lo+i*(hi-lo)/4
  out.append(f'<path d="M85 {y(v)}h735" stroke="#345261"/><text x="10" y="{y(v)+5}" fill="#d6e3ee">£{v:.2f}</text>')
 for j,(label,c) in enumerate([('Naked Trader','#80b6ff'),('Momentum','#ffac61'),('Benchmark','#57ddba')]):
  pts=' '.join(f'{85+735*i/len(rows):.2f},{y(v):.2f}' for i,v in enumerate([100]+[r[j+1] for r in rows]))
  out.append(f'<text x="{85+j*245}" y="29" fill="{c}">{label}   £{rows[-1][j+1]:.2f}</text><polyline points="{pts}" stroke="{c}" stroke-width="2.5" fill="none"/>')
 out.append(f'<text x="85" y="273" fill="white">{rows[0][0]}</text><text x="735" y="273" fill="white">{rows[-1][0]}</text></svg>')
 return ''.join(out)
