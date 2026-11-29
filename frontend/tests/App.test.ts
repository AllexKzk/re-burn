// @vitest-environment jsdom
import { createApp } from 'vue'
import { expect, test } from 'vitest'
import App from '../src/App.vue'

test('displays a greeting', () => {
  const element = document.createElement('div')
  const app = createApp(App)
  app.mount(element)
  expect(element.textContent).toBe('Hello, world!')
  app.unmount()
})
