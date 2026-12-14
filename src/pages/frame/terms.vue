<!--
Copyright (c) 2026 ls-jl.
SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.

本文件是 Pb 项目的一部分。
可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。

This file is part of Pb.
Choose GNU AGPL version 3 only, or separate written authorization
from the applicable rightsholder(s), limited to the rights expressly granted.

第三方材料仍适用其原有许可。
Third-party materials remain under their respective licenses.
-->
<template>
  <div class="terms" :style="pageStyle">
    <div class="heading">
      <text class="title" :style="textStyle">Pb 浏览器用户条款与风险告知</text>
      <text class="theme" :style="actionStyle" @click="dark = !dark">{{ dark ? '浅色' : '深色' }}</text>
    </div>
    <scroller ref="viewport" class="viewport" :loadmoreoffset="0" @scroll="onScroll" @scrollend="measure" @loadmore="atEnd" @touchend="measure">
      <div ref="body" class="body">
        <text class="line" :style="textStyle">条款版本 1.1 · 重点摘要</text>
        <text class="line" :style="textStyle">本条款仅适用于浏览器。不同意仍可使用离线元素周期表。</text>
        <text v-if="noSandbox" class="line" :style="warningStyle">本版本未启用 Chromium 沙箱，请只访问可信网页，不要输入敏感信息。</text>
        <text v-if="maliOnly" class="line" :style="warningStyle">本安装包仅适用于采用 Arm 授权 Mali GPU 的设备，使用 CPU 渲染也不例外。</text>
        <text class="line" :style="textStyle">同意后，浏览器默认会为公告、更新和网络登录检测等服务联网。自动上传诊断默认关闭，需另行同意。</text>
        <text class="line" :style="textStyle">完整条款</text>
        <text class="line" :style="textStyle">1. 项目性质　Pb 是独立开发的开源实验项目，不是设备厂商的官方浏览器。部分功能可能无法在你的设备或固件上正常使用。</text>
        <text v-if="noSandbox" class="line" :style="warningStyle">2. 安全风险　此版本未启用 Chromium 沙箱，网页进程缺少这层隔离。恶意网页一旦利用浏览器漏洞，可能读取本机数据或影响设备。请仅在受控环境访问可信内容，不要登录敏感账号或输入密码、验证码、支付信息。</text>
        <text v-else class="line" :style="warningStyle">2. 安全风险　请谨慎访问网站，不要向不可信页面提供账号、密码、验证码或支付信息。</text>
        <text v-if="maliOnly" class="line" :style="textStyle">3. 适用设备　本安装包包含专有图形驱动，仅适用于采用 Arm 授权 Mali GPU 的设备。使用 CPU 渲染或自动回退不改变适用范围。</text>
        <text v-else class="line" :style="textStyle">3. 适用设备　请使用与设备硬件和固件匹配的版本，部分图形与媒体能力可能不可用。</text>
        <text class="line" :style="warningStyle">4. 稳定性　浏览网页、播放视频或运行游戏可能导致卡顿、发热、异常退出、设备重启或数据丢失。请提前备份重要资料，出现异常时停止使用。</text>
        <text class="line" :style="textStyle">5. 第三方服务　网站、扩展及代理由各自的提供者运营。扩展可按获准权限读取或修改网页，代理可能看到网络请求。请核实来源，谨慎授予权限。</text>
        <text class="line" :style="textStyle">6. 数据与隐私　书签、历史、Cookie 和站点数据可保存在本机。默认在本机保留最近最多 2 MiB 运行日志，可在设置中停止记录或清空日志。</text>
        <text class="line" :style="textStyle">点击「同意」不会授权自动上传诊断。只有另行授权后才会自动发送设备信息和脱敏日志，可随时在设置中撤销。手动反馈每次发送前单独确认。</text>
        <text class="line" :style="textStyle">公告、自动检查更新、更新服务器异常报告和网络登录检测默认开启，各有独立开关，不依赖诊断授权。可用总开关暂停自动联网，但这不会阻止你打开的网页联网。接收请求的服务器可见来源 IP。第三方服务另有隐私规则。</text>
        <text class="line" :style="warningStyle">启动页诊断上传不跟随浏览器代理，可能直连或使用系统环境代理。网络登录检测使用 HTTP。设置了手动代理时，检测默认关闭，也可选择跟随代理或绕过代理直连。</text>
        <text class="line" :style="textStyle">7. 开源与版权　Pb 原创代码按 AGPL-3.0-only 或另行取得的作者书面授权提供。适用的 Mali 链接例外及第三方许可各自有效。本条款不限制你依开源许可证享有的权利。完整声明见周期表的「许可证」。</text>
        <text class="line" :style="warningStyle">8. 责任范围　在适用法律允许的范围内，本项目按现状提供，不承诺持续可用或适合特定用途。本条款不排除依法不能免除的责任，不影响你的法定权利。</text>
        <text class="line" :style="textStyle">9. 同意与变更　点击「同意」后可使用浏览器。同意记录保存在本机，条款版本或重要风险变化时将重新询问。若记录未能保存，仅本次有效。</text>
      </div>
    </scroller>
    <div class="actions">
      <text class="button" :style="actionStyle" @click="decline">不同意</text>
      <text v-if="reached" class="button agree" @click="agree">同意</text>
      <text v-else class="button locked" :style="mutedStyle">滑到底部</text>
    </div>
    <div v-if="reserveHomeBar" class="home-bar-space"></div>
  </div>
</template>

<script>
import themes from '../../data/periodic-theme.json'
import { browserPlayer } from 'browser'

// Falcon uses the native page orientation, independent of browser rotation.
function reserveHomeBar() {
  try {
    const raw = browserPlayer.getSystemDisplayConfig()
    const screen = typeof raw === 'string' ? JSON.parse(raw) : raw
    return Number.isFinite(screen.width) && Number.isFinite(screen.height) &&
      screen.width >= 480 && screen.height > screen.width
  } catch (_) { return false }
}

export default {
  name: 'browser-terms',
  props: { noSandbox: Boolean, maliOnly: Boolean, decisionEpoch: Number },
  data() {
    return { dark: true, reserveHomeBar: reserveHomeBar(), reached: false, done: false, epoch: 0, timer: null, dirty: false, offset: 0,
      retry: 0, nativeEnd: false, contentHeight: 0 }
  },
  computed: {
    theme() { return themes[this.dark ? 'dark' : 'light'] },
    pageStyle() { return { backgroundColor: this.theme.background } },
    textStyle() { return { color: this.theme.text } },
    actionStyle() { return { color: this.theme.accent, backgroundColor: this.theme.surface } },
    mutedStyle() { return { color: this.theme.muted, backgroundColor: this.theme.surface } },
    warningStyle() { return { color: this.dark ? '#ffca98' : '#90320d' } },
  },
  mounted() { this.$nextTick(() => this.measure()) },
  beforeDestroy() { this.finish() },
  methods: {
    finish() {
      this.done = true
      this.epoch++
      if (this.timer !== null) clearTimeout(this.timer)
      this.timer = null
    },
    agree() {
      if (this.done || !this.reached) return
      this.finish()
      this.$emit('decision', true, this.decisionEpoch)
    },
    decline() {
      if (this.done) return
      this.finish()
      this.$emit('decision', false, this.decisionEpoch)
    },
    atEnd() {
      this.nativeEnd = this.offset > 0
      this.measure()
    },
    onScroll(event) {
      if (this.done || this.reached) return
      const e = event && (event.detail || event)
      const y = e && e.contentOffset && e.contentOffset.y
      if (Number.isFinite(y)) this.offset = Math.max(0, -y)
      const height = e && e.contentSize && e.contentSize.height
      if (Number.isFinite(height) && height > 0) this.contentHeight = height
      this.measure()
    },
    measure() {
      if (this.done || this.reached) return
      if (this.timer !== null) { this.dirty = true; return }
      const epoch = this.epoch
      this.timer = setTimeout(async () => {
        this.dirty = false
        let timeout
        let measured = false
        try {
          const dom = (this.$page || this.$parent.$page).$dom
          const rect = async ref => {
            const value = await dom.getComponentRect(ref)
            return value && (value.size || value)
          }
          const [view, body] = await Promise.race([
            Promise.all([rect(this.$refs.viewport), rect(this.$refs.body)]),
            new Promise(resolve => { timeout = setTimeout(() => resolve([]), 350) }),
          ])
          if (this.epoch !== epoch || !view || !body ||
              !Number.isFinite(view.height) || !Number.isFinite(body.height) ||
              view.height <= 0 || body.height <= 0) return
          measured = true
          const shift = Number.isFinite(view.top) && Number.isFinite(body.top) ? view.top - body.top : 0
          if (Math.max(body.height, this.contentHeight) <= view.height + Math.max(shift, this.offset) + 1) this.reached = true
        } catch (_) { /* Older firmware may only signal loadmore. */ }
        finally {
          clearTimeout(timeout)
          this.timer = null
          if (this.dirty) this.measure()
          else if (!this.done && !measured) {
            if (this.nativeEnd) this.reached = true
            else if (this.retry++ < 2) this.measure()
          }
        }
      }, 48)
    },
  },
}
</script>

<style scoped>
.terms { width: 100vw; height: 100vh; flex-direction: column; }
.heading { height: 46px; flex-direction: row; padding-left: 14px; padding-right: 14px; align-items: center; }
.title { flex: 1; font-size: 15px; }
.theme { width: 48px; line-height: 34px; height: 34px; border-radius: 6px; text-align: center; font-size: 13px; }
.viewport { flex: 1; }
.body { padding-left: 16px; padding-right: 16px; padding-bottom: 8px; }
.line { margin-top: 9px; font-size: 15px; line-height: 22px; }
.actions { height: 62px; flex-direction: row; align-items: center; justify-content: center; }
.home-bar-space { height: 24px; }
.button { width: 100px; margin-left: 5px; margin-right: 5px; height: 44px; line-height: 44px; font-size: 16px; text-align: center; border-radius: 7px; }
.agree { background-color: #8fd0ff; color: #081018; }
.locked { opacity: 0.65; font-size: 14px; }
</style>
