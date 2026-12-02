import { BasePage } from '../../base-page.js'
import BrowserComponent from './browser.vue'

class PageBrowser extends BasePage {
  onLoad(options) {
    this.lifecycleName = 'browser'
    super.onLoad(options)
    this.setRootComponent(BrowserComponent)
  }
}

export default PageBrowser
