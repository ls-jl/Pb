<template>
  <div ref="root" class="page">
    <text class="title">Native window focus comparison</text>
    <text class="status">{{ result }}</text>
    <textarea ref="editor" class="editor" :softInputEnable="true" :showCursor="true" placeholder="Tap to open system keyboard"></textarea>
  </div>
</template>
<script>
import {focusProbe} from 'focusprobe'
import am from '$am'
let nextPage=0
export default {
  data(){return {result:'Waiting for mounted element',timer:null,page:0}},
  mounted(){
    this.page=++nextPage
    let count=0,previous=''
    this.timer=setInterval(()=>{
      if(++count>1800){clearInterval(this.timer);this.timer=null;return}
      let old='unknown';try{old=String(am.hasWindowFocus())}catch(_){}
      let observed='';try{observed=focusProbe.sample(this.$refs.root,this.page)}catch(e){observed='native-error:'+String(e)}
      this.result='old API: '+old+' / '+observed
      const shape=this.result.replace(/,"monotonic_ms":[0-9]+/,'')
      if(shape!==previous){previous=shape;console.log('PB_FOCUS_PROBE '+shape)}
    },100)
  },
  beforeDestroy(){if(this.timer!=null)clearInterval(this.timer);this.timer=null}
}
</script>
<style scoped>
.page{width:100%;height:100%;background-color:#edf2f5;padding:12px;flex-direction:column}
.title{font-size:20px;color:#17452c;height:30px}
.status{font-size:14px;color:#17232b;flex:1}
.editor{height:55px;background-color:#ffffff;color:#111111;font-size:20px}
</style>
