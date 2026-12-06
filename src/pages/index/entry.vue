<template>
  <div class="entry-page">
    <periodic-table v-if="showTable"></periodic-table>
  </div>
</template>

<script>
import { browserPlayer } from 'browser'
import PeriodicTable from './index.vue'
import { BrowserEntry } from '../../utils/browser-entry'

export default {
  name: 'entry',
  components: { PeriodicTable },
  data() { return { showTable: false } },
  mounted() { this.onShow() },
  beforeDestroy() { this.closeEntry() },
  methods: {
    onShow() {
      if (this.entry && this.entry.visible) return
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
