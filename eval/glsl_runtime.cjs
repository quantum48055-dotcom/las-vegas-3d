// Runtime GLSL parity (loop 14): runs web/facade.glsl and led.glsl as real WebGL2 fragment shaders in headless
// Chrome, with the uniforms / #defines web/shader_params.js gives the viewer, over fixed coordinate patches into a
// float target, and writes the pixels as raw float32 to <outdir>/<name>.f32 for eval/glsl_runtime.py (numpy references).
// Usage: node eval/glsl_runtime.cjs <chrome-path> <outdir>
const fs = require('fs');
const path = require('path');
const { ROOT, openBrowser } = require('./browser.cjs');
const N = 512;
(async () => {
  const b = await openBrowser(process.argv[2]);
  const page = await b.newPage();
  await page.goto(b.base + '/__blank');
  const data = {};
  for (const k of ['facade', 'led', 'neon']) data[k] = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', k + '.json')));
  const cases = JSON.parse(fs.readFileSync(path.join(process.argv[3], 'cases.json')));
  const out = await page.evaluate(async ({ data, cases, N }) => {
    const P = await import('/shader_params.js');
    const src = {};
    for (const k of ['facade', 'led', 'neon']) src[k] = await (await fetch(`/${k}.glsl`)).text();
    const gl = document.createElement('canvas').getContext('webgl2');
    if (!gl.getExtension('EXT_color_buffer_float')) throw new Error('no float target');
    const tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA32F, N, N);
    gl.bindFramebuffer(gl.FRAMEBUFFER, gl.createFramebuffer());
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    gl.viewport(0, 0, N, N);
    const res = {};
    for (const c of cases) {
      const head = '#version 300 es\nprecision highp float;\nprecision highp int;\nout vec4 lvOut;\nuniform vec2 uOrg;\nuniform vec2 uStep;\n';
      const defs = '';
      const main = `\nvoid main(){ vec2 q = uOrg + (gl_FragCoord.xy) * uStep; ${c.main} }\n`;
      const mk = (type, s) => { const sh = gl.createShader(type); gl.shaderSource(sh, s); gl.compileShader(sh); if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) throw new Error(c.name + ': ' + gl.getShaderInfoLog(sh)); return sh; };
      const prog = gl.createProgram();
      gl.attachShader(prog, mk(gl.VERTEX_SHADER, '#version 300 es\nvoid main(){ vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2); gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0); }'));
      gl.attachShader(prog, mk(gl.FRAGMENT_SHADER, head + defs + src[c.shader] + main));
      gl.linkProgram(prog);
      if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
      gl.useProgram(prog);
      const u = (n) => gl.getUniformLocation(prog, n);
      gl.uniform2f(u('uOrg'), ...c.org);
      gl.uniform2f(u('uStep'), ...c.step);
      for (const [k, n] of Object.entries(P.FACADE_UNIFORMS)) gl.uniform1f(u(n), data.facade[k]);
      for (const [k, n] of Object.entries(P.LED_UNIFORMS)) gl.uniform1f(u(n), data.led[k]);
      { const r = P.roomUniforms(data.facade); gl.uniform4f(u('uRoom'), ...r.uRoom); gl.uniform3f(u('uRoom2'), ...r.uRoom2); gl.uniform4f(u('uShop'), ...r.uShop); gl.uniform4f(u('uRelief'), ...r.uRelief); gl.uniform3f(u('uGoods'), ...r.uGoods); gl.uniform4f(u('uGoods2'), ...r.uGoods2); gl.uniform4f(u('uAwning'), ...r.uAwning); }
      for (const [n, v] of Object.entries(P.neonUniforms(data.neon))) gl.uniform4f(u(n), ...v);
      gl.uniform3f(u('uLedA'), ...data.led.color_a);
      gl.uniform3f(u('uLedB'), ...data.led.color_b);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      const px = new Float32Array(N * N * 4);
      gl.readPixels(0, 0, N, N, gl.RGBA, gl.FLOAT, px);
      let s = '';
      const by = new Uint8Array(px.buffer);
      for (let i = 0; i < by.length; i += 32768) s += String.fromCharCode(...by.subarray(i, i + 32768));
      res[c.name] = btoa(s);
    }
    return res;
  }, { data, cases, N });
  for (const [k, v] of Object.entries(out)) fs.writeFileSync(path.join(process.argv[3], k + '.f32'), Buffer.from(v, 'base64'));
  console.log('GLSL_RUNTIME_OK ' + JSON.stringify({ cases: Object.keys(out), errors: b.errors }));
  await b.close();
})().catch((e) => { console.error(e); process.exit(1); });
