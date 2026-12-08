# MIT License
#
# Copyright (c) 2026 Vincentwei1021
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
#
# 上の表示は MG Styles 15（https://github.com/Vincentwei1021/mg-styles-15、
# commit 3d7fcf7）の demos/09-bauhaus/film.js から、緩急の関数（io2・in2・prog・clamp）と
# 図形の考え方（扇形・半円・正方形の分割、網目の整数倍の移動、オーバーシュートなし）を
# 借りたため残している。
"""試行（2026-12-08、trial/mg-bauhaus-reel。main には入れない）：リールの型に Bauhaus の「図形の層」を重ねる。

今の型（templates/reel_1920.html をコピーして文面を入れた reel.html）は書きかえず、
その html を読んで図形の層（SVG、文字の下）を差しこんだ別の html を作る。書き出しは今の render_reel.py のまま。

  python3 templates/reel_bauhaus_layer.py build  <reel.html> <出力.html>
  python3 templates/reel_bauhaus_layer.py check  <html> 2.9 6.6 ...   # 文字と図形の重なり・安全域を数える
  python3 templates/reel_bauhaus_layer.py stills <html> <出力フォルダ> 2.9 6.6 ...
  python3 templates/render_reel.py <出力.html> <出力.mp4>

決まり（CLAUDE.md の13、brand.css が正本。ユーロの前提 12/8 17:17）
- 色は brand.css の変数だけ（--es・--es2・--it・--it-stripe・--logo-l）。緑は細い線だけ
- 場面の時刻は reel.html の S をそのまま読む（3.2／7.0／10.8／14.4 秒）。120 BPM には合わせず、場面の頭から 0.5 秒ごとに1動作
- 図形は網目 90px（縦の原点はキッカーの上端 330px）の上で動き、移動は網目の整数倍。字幕の右（x>900）と安全域の外には置かない
- 図形は文字の下に敷く。置き場所は見出し・字幕のあいだの空き（y 870〜1230。字幕の箱まで 60px 空ける）。文字は足さない
- 写真・映像・音は使わない
- 位置は今の型の文字の位置（over 430px、big 500px、fact 470px、view 420px、cap 1290px）に合わせた固定値。
  型の文字の位置が変わったら、check で重なりを数えて直す
"""
import json, pathlib, sys
from playwright.sync_api import sync_playwright

LAYER = r"""
<style>
#bh{position:absolute;left:0;top:0;width:1080px;height:1920px;pointer-events:none}
#bh .es{fill:var(--es)} #bh .es2{fill:var(--es2)} #bh .it{fill:var(--it)} #bh .its{fill:var(--it-stripe)} #bh .gold{fill:var(--logo-l)}
</style>
<svg id="bh" viewBox="0 0 1080 1920" xmlns="http://www.w3.org/2000/svg">
 <g id="bh1"><rect id="b1d" class="gold" x="493" y="870" width="4" height="0"/><circle id="b1c" class="es" cx="270" cy="1050" r="180"/><rect id="b1s" class="it" x="540" y="870" width="0" height="0"/></g>
 <g id="bh2"><path id="b2q" class="es"/><path id="b2t" class="es2"/></g>
 <g id="bh3"><rect id="b3l" class="it" x="540" y="1050" width="90" height="180"/><rect id="b3r" class="it" x="630" y="1050" width="90" height="180"/><path id="b3h" class="it"/><rect id="b3g" class="its" x="528" y="1230" width="6" height="0"/></g>
 <g id="bh4"><path id="b4l" class="es"/><path id="b4r" class="it"/></g>
</svg>
<script>
(()=>{
// 緩急（MG Styles 15 の film.js から。MIT）
const clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x));
const io2=u=>(u<0.5?2*u*u:1-Math.pow(-2*u+2,2)/2);   // power2.inOut、オーバーシュートなし
const in2=u=>u*u;                                      // 着地は止まるように
const prog=(t,t0,t1)=>clamp((t-t0)/(t1-t0));
const M=90, Y0=330, YB=1230;  // 網目 90px。縦の原点はキッカーの上端 330px（安全域の上端 285px＋半網目）。図形の下端は YB（字幕の箱 1290px の 60px 上）
const svg=document.getElementById('bh');
document.body.insertBefore(svg,document.body.firstChild);  // 文字の下に敷く（帯・キッカーより下）
const $=id=>document.getElementById(id);
const sector=(px,py,r,a0)=>{const a1=a0+Math.PI/2;return `M${px},${py}L${px+r*Math.cos(a0)},${py+r*Math.sin(a0)}A${r},${r} 0 0 1 ${px+r*Math.cos(a1)},${py+r*Math.sin(a1)}Z`};
const semi=(cx,cy,r,a0)=>{const a1=a0+Math.PI;return `M${cx+r*Math.cos(a0)},${cy+r*Math.sin(a0)}A${r},${r} 0 0 1 ${cx+r*Math.cos(a1)},${cy+r*Math.sin(a1)}Z`};
const tri=(x0,y1,w)=>`M${x0},${y1}L${x0+w},${y1}L${x0},${y1-w}Z`;
const DEG=Math.PI/180;
function bh(t){
  // 各場面の図形の濃さは、その場面の文字の濃さに合わせる（切りかえの時刻は型の S のまま）
  for(let i=1;i<=4;i++){const s=$('s'+i);$('bh'+i).style.opacity=s?s.style.opacity||0:0;}
  // 場面1 表紙：左に赤い円、右に青い正方形、あいだに金の仕切り
  let a=S[0][0];
  $('b1d').setAttribute('height',360*io2(prog(t,a,a+0.5)));
  const u1=in2(prog(t,a+0.2,a+0.5)); $('b1c').setAttribute('cx',270-4*M*(1-u1)); $('b1c').style.opacity=t>=a+0.2?1:0;
  const s1=io2(prog(t,a+0.7,a+1.0))*360; $('b1s').setAttribute('width',s1);$('b1s').setAttribute('height',s1);$('b1s').setAttribute('y',YB-s1);
  // 場面2 スペイン：赤の四分円が角を軸に90°回る、黄の三角が1網目すべる
  a=S[1][0];
  $('b2q').setAttribute('d',sector(360,YB,270,(180+90*io2(prog(t,a+0.8,a+1.3)))*DEG));
  const k2=io2(prog(t,a+0.3,a+0.6));
  $('b2t').setAttribute('d',tri(720-M*io2(prog(t,a+1.8,a+2.3)),YB,180*k2));
  // 場面3 イタリア：青の正方形が2つに割れる、青の半円が1網目すべる、緑は細い線だけ
  a=S[2][0];
  const k3=io2(prog(t,a+0.3,a+0.6));
  // 場面3は文字（チップ）が下まで来るので、図形は2網目の高さ（y 1050〜1230）に収める
  $('b3l').setAttribute('height',180*k3);$('b3r').setAttribute('height',180*k3);
  $('b3l').setAttribute('y',YB-180*k3);$('b3r').setAttribute('y',YB-180*k3);
  $('b3r').setAttribute('x',630+M*io2(prog(t,a+0.8,a+1.3)));
  $('b3h').setAttribute('d',semi(360-M*io2(prog(t,a+1.8,a+2.3)),YB,135*io2(prog(t,a+0.5,a+0.8)),180*DEG));
  const g3=180*io2(prog(t,a+1.3,a+1.8)); $('b3g').setAttribute('height',g3);$('b3g').setAttribute('y',YB-g3);  // 緑は正方形の左の細い線（brand.css の .bar-it と同じ並び）
  // 場面4 まとめ：左の赤い半円と右の青い半円が中央で1つの円になり、また左右にほどける（ロゴの下に収めるため半径 90px）
  a=S[3][0];
  const k4=io2(prog(t,a+0.1,a+0.4));
  const m4=2*M*(io2(prog(t,a+0.6,a+1.2))-io2(prog(t,a+2.0,a+2.6)));
  $('b4l').setAttribute('d',semi(315+m4,YB-90,90*k4,90*DEG));
  $('b4r').setAttribute('d',semi(675-m4,YB-90,90*k4,-90*DEG));
}
const base=window.setFrame;
window.setFrame=f=>{base(f);bh(f/FPS);};
window.setFrame(0);
})();
</script>
"""

CHECK_JS = r"""t=>{
  setFrame(Math.round(t*30));
  const vis=el=>{let o=1;for(let e=el;e&&e!==document.body;e=e.parentElement){const s=getComputedStyle(e);o*=+s.opacity;if(s.display==='none')return 0}return o};
  const texts=[...document.querySelectorAll('.kicker,.over,.h,.who,.chips span,.src,.logo,.lab,.cap')].filter(e=>vis(e)>0.5&&e.textContent.trim());
  const shapes=[...document.querySelectorAll('#bh circle,#bh rect,#bh path')].filter(e=>vis(e)>0.05).map(e=>({id:e.id,r:e.getBoundingClientRect()})).filter(s=>s.r.width>1&&s.r.height>1);
  const ov=(a,b)=>a.left<b.right&&b.left<a.right&&a.top<b.bottom&&b.top<a.bottom;
  const out=[];
  for(const e of texts){const r=e.getBoundingClientRect();
    const hits=shapes.filter(s=>ov(r,s.r)).map(s=>s.id);
    out.push({cls:e.className,text:e.textContent.trim().slice(0,16),top:Math.round(r.top),bottom:Math.round(r.bottom),right:Math.round(r.right),inSafe:r.top>=285&&r.bottom<=1635,hits});}
  return {t,texts:out,shapes:shapes.map(s=>({id:s.id,l:Math.round(s.r.left),t:Math.round(s.r.top),r:Math.round(s.r.right),b:Math.round(s.r.bottom)}))};
}"""


def build(src, out):
    src = pathlib.Path(src); out = pathlib.Path(out)
    html = src.read_text()
    assert "window.setFrame=setFrame" in html and "const S=" in html, "今のリールの型（setFrame と S）ではない"
    i = html.rindex("</body>")
    out.write_text(html[:i] + LAYER + html[i:])
    print("ok", out)


def _page(p, html):
    html = pathlib.Path(html).resolve()
    tpl = pathlib.Path(__file__).resolve().parent
    import shutil
    if not (html.parent / "brand.css").exists(): shutil.copy(tpl / "brand.css", html.parent / "brand.css")
    if not (html.parent / "fonts").exists(): shutil.copytree(tpl / "fonts", html.parent / "fonts")
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
    pg.goto(html.as_uri()); pg.wait_for_timeout(800)
    return b, pg


def check(html, times):
    bad = 0
    with sync_playwright() as p:
        b, pg = _page(p, html)
        for t in times:
            r = pg.evaluate(CHECK_JS, t)
            for x in r["texts"]:
                flag = ("重なり:" + ",".join(x["hits"]) if x["hits"] else "") + ("" if x["inSafe"] else " 安全域の外")
                bad += bool(flag.strip())
                print(f"{t:5.2f}s {x['cls'][:10]:10} {x['text']:16} y{x['top']}-{x['bottom']} 右{x['right']} {flag}")
            print(f"{t:5.2f}s 図形: " + json.dumps(r["shapes"], ensure_ascii=False))
        b.close()
    print("問題", bad)
    return bad


def stills(html, outdir, times):
    outdir = pathlib.Path(outdir); outdir.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b, pg = _page(p, html)
        for t in times:
            pg.evaluate("f=>setFrame(f)", round(t * 30))
            path = outdir / f"{pathlib.Path(html).stem}_{t:05.2f}s.png"
            pg.screenshot(path=str(path)); print(path)
        b.close()


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 3 and a[0] == "build": build(a[1], a[2])
    elif len(a) >= 3 and a[0] == "check": sys.exit(1 if check(a[1], [float(x) for x in a[2:]]) else 0)
    elif len(a) >= 4 and a[0] == "stills": stills(a[1], a[2], [float(x) for x in a[3:]])
    else: print(__doc__); sys.exit(2)
