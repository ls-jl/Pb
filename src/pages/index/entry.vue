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
  <div class="entry-page">
    <periodic-table v-if="showTable" :skip-recovery="skipRecovery"></periodic-table>
  </div>
</template>

<script>
import { browserPlayer } from 'browser'
import PeriodicTable from './index.vue'
import { BrowserEntry } from '../../utils/browser-entry'

export default {
  name: 'entry',
  components: { PeriodicTable },
  data() { return { showTable: false, skipRecovery: false, entryVisible: false } },
  mounted() { this.onShow() },
  beforeDestroy() { this.closeEntry() },
  methods: {
    onShow() {
      if (this.entryVisible) return
      this.entryVisible = true
      const options = this.$page && this.$page.options
      this.skipRecovery = !!options && options.termsReturn === 'table'
      if (this.skipRecovery) {
        // Consume only the return navigation, not the saved startup preference.
        this.$page.options = { ...options, termsReturn: '' }
        this.showTable = true
        return
      }
      if (!Object.prototype.hasOwnProperty.call(this, 'entry')) {
        Object.defineProperty(this, 'entry', { value: null, writable: true, configurable: true })
      }
      this.entry = new BrowserEntry({
        native: browserPlayer,
        table: () => { this.showTable = true },
        navigate: (page, options) => $falcon.navTo(page, options),
        options: () => this.$page && this.$page.options || {},
      })
      this.entry.show()
    },
    closeEntry() {
      this.entryVisible = false
      if (this.entry) this.entry.hide()
      this.entry = null
      this.showTable = false
    },
    onHide() { this.closeEntry() },
    onUnload() { this.closeEntry() },
  },
}
</script>

<style scoped>
.entry-page { width: 100vw; height: 100vh; background-color: #f7f9fb; overflow: hidden; }
</style>
