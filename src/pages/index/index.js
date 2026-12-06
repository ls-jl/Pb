import { BasePage } from '../../base-page.js'
import EntryComponent from './entry.vue'

class PageIndex extends BasePage {
  onLoad(options) {
    this.lifecycleName = 'index'
    super.onLoad(options)
    // Falcon creates the native root during onLoad, not after an async onShow.
    this.setRootComponent(EntryComponent)
  }
}

export default PageIndex
