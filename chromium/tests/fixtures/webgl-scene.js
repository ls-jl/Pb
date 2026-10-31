window.createPenScene = canvas => {
  canvas.width=canvas.clientWidth || innerWidth;
  canvas.height=canvas.clientHeight || innerHeight;
  const gl=canvas.getContext('webgl',{alpha:false,antialias:false});
  if(!gl) throw new Error('WebGL unavailable');
  function shader(type,source) {
    const item=gl.createShader(type);gl.shaderSource(item,source);gl.compileShader(item);
    if(!gl.getShaderParameter(item,gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(item));
    return item;
  }
  const program=gl.createProgram();
  gl.attachShader(program,shader(gl.VERTEX_SHADER,'attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}'));
  gl.attachShader(program,shader(gl.FRAGMENT_SHADER,'precision mediump float;uniform float t;void main(){gl_FragColor=vec4(0.2+0.2*sin(t),0.6,0.9,1.);}'));
  gl.linkProgram(program);gl.useProgram(program);
  if(!gl.getProgramParameter(program,gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program));
  gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,1,-1,0,1]),gl.STATIC_DRAW);
  const p=gl.getAttribLocation(program,'p');gl.enableVertexAttribArray(p);gl.vertexAttribPointer(p,2,gl.FLOAT,false,0,0);
  const t=gl.getUniformLocation(program,'t');
  function draw(now) {gl.uniform1f(t,now/1000);gl.drawArrays(gl.TRIANGLES,0,3);}
  draw.check=()=> {
    // The default drawing buffer is cleared after presentation. Repaint only
    // after measurement, then validate the real GPU pixels synchronously.
    draw(performance.now());
    gl.finish();
    const pixel=new Uint8Array(4);
    gl.readPixels(Math.floor(canvas.width/2),Math.floor(canvas.height/2),1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixel);
    return {pixel:Array.from(pixel),error:gl.getError()};
  };
  return draw;
};
