import { BasePage } from '../../base-page.js'
import IndexComponent from './index.vue'
import { browserPlayer } from 'browser'
import { BrowserEntry } from '../../utils/browser-entry'

class PageIndex extends BasePage {
  onLoad(options) {
    this.lifecycleName = 'index'
    super.onLoad(options)
    this.entry = new BrowserEntry({ native: browserPlayer,
      table: () => this.setRootComponent(IndexComponent),
      navigate: (page, value) => $falcon.navTo(page, value),
      options: () => this.options || {},
    })
  }
  onShow() {
    super.onShow()
    if (this.entry) this.entry.show()
  }
  onHide() {
    if (this.entry) this.entry.hide()
    super.onHide()
  }
  onUnload() {
    if (this.entry) this.entry.hide()
    super.onUnload()
  }
}

export default PageIndex
