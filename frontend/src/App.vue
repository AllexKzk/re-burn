<script setup lang="ts">
import { ref } from 'vue'
import PlanetView from './cemetery3d/components/PlanetView.vue'
import type { CemeterySite } from './cemetery3d/domain/types'

type Plot = { x: number; y: number; price: number }
type ViewMode = 'planet' | 'grid'

const priceFormat = new Intl.NumberFormat('en-US', { useGrouping: false, minimumFractionDigits: 2, maximumFractionDigits: 2 })
const activeView = ref<ViewMode>('planet')
const activeCemetery = ref<CemeterySite | null>(null)
const plots = ref<Plot[]>([])
const selected = ref<Plot | null>(null)
const price = ref('')
const loading = ref(true)
const saving = ref(false)
const error = ref('')

function switchView(mode: ViewMode) {
  activeView.value = mode
  if (mode === 'grid' && plots.value.length === 0) {
    void loadGrid()
  }
}

function handleEnterCemetery(site: CemeterySite) {
  activeCemetery.value = site
  switchView('grid')
}

async function loadGrid() {
  loading.value = true
  error.value = ''
  try {
    const response = await fetch('/cemetery')
    if (!response.ok) throw new Error('Unable to load the cemetery. Please try again.')
    plots.value = (await response.json()).plots
  } catch {
    error.value = 'Unable to load the cemetery. Please try again.'
  } finally {
    loading.value = false
  }
}

function selectPlot(plot: Plot) {
  selected.value = plot
  price.value = ''
  error.value = ''
}

async function savePrice() {
  if (!selected.value) return
  const amount = Number(price.value)
  if (!price.value || !Number.isFinite(amount) || amount < 1) {
    error.value = 'Enter a valid price of at least $1.'
    return
  }
  saving.value = true
  error.value = ''
  try {
    const response = await fetch('/cemetery/plots', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ x: selected.value.x, y: selected.value.y, price: amount }),
    })
    if (!response.ok) throw new Error('Unable to update the price.')
    plots.value = (await response.json()).plots
    selected.value = plots.value.find((plot) => plot.x === selected.value?.x && plot.y === selected.value?.y) ?? null
    price.value = ''
  } catch {
    error.value = 'Unable to update the price. Please try again.'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="app-shell">
    <header class="header page-header">
      <span class="brand">RE:BURN <span class="brand-mark">✳</span></span>
      <nav
        class="view-toggle"
        aria-label="Cemetery view mode"
      >
        <button
          type="button"
          class="toggle-btn"
          :class="{ active: activeView === 'planet' }"
          :aria-pressed="activeView === 'planet'"
          data-view-toggle="planet"
          @click="switchView('planet')"
        >
          3D Planet
        </button>
        <button
          type="button"
          class="toggle-btn"
          :class="{ active: activeView === 'grid' }"
          :aria-pressed="activeView === 'grid'"
          data-view-toggle="grid"
          @click="switchView('grid')"
        >
          Plot Grid
        </button>
      </nav>
      <span class="header-label">CEMETERY VALUATION</span>
    </header>

    <PlanetView
      v-if="activeView === 'planet'"
      @enter-cemetery="handleEnterCemetery"
    />

    <main
      v-else
      class="page"
    >
      <section class="intro">
        <p class="eyebrow">
          {{ activeCemetery ? `${activeCemetery.city} · ${activeCemetery.name}` : 'A PLACE TO REMEMBER' }}
        </p>
        <h1>Every place has<br><em>its value.</em></h1>
        <p class="description">
          Explore the cemetery and set a price for any plot. Nearby plots change in response.
        </p>
      </section>

      <section
        class="workspace"
        aria-label="Cemetery valuation"
      >
        <div class="grid-panel">
          <div class="section-heading">
            <div>
              <p class="eyebrow">
                THE CEMETERY
              </p><h2>Explore the plots</h2>
            </div>
            <span class="plot-count">5 × 5 PLOTS</span>
          </div>
          <p
            v-if="loading"
            class="status"
            role="status"
          >
            Loading cemetery…
          </p>
          <div
            v-else-if="plots.length"
            class="grid-scroll"
          >
            <div
              class="grid"
              aria-label="Cemetery plots"
            >
              <button
                v-for="plot in plots"
                :key="`${plot.x}-${plot.y}`"
                type="button"
                class="plot"
                :class="{ selected: selected?.x === plot.x && selected?.y === plot.y }"
                :aria-label="`Plot ${plot.x + 1}, ${plot.y + 1}: $${priceFormat.format(plot.price)}`"
                :title="`$${priceFormat.format(plot.price)}`"
                :aria-pressed="selected?.x === plot.x && selected?.y === plot.y"
                :disabled="saving"
                data-plot
                @click="selectPlot(plot)"
              >
                ${{ priceFormat.format(plot.price) }}
              </button>
            </div>
          </div>
          <button
            v-else
            type="button"
            class="retry"
            @click="loadGrid"
          >
            Try again
          </button>
          <div class="grid-footer">
            <span>SELECT A PLOT TO EDIT</span><span>PRICES IN USD</span>
          </div>
        </div>

        <aside class="editor">
          <p class="eyebrow">
            PLOT DETAILS
          </p>
          <h2>Make your mark<span class="accent">.</span></h2>
          <template v-if="selected">
            <p class="editor-copy">
              Set a price for this plot to see how its surroundings respond.
            </p>
            <div class="detail-row">
              <span>Selected plot</span><strong>{{ selected.x + 1 }} / {{ selected.y + 1 }}</strong>
            </div>
            <div class="detail-row">
              <span>Current value</span><strong>${{ priceFormat.format(selected.price) }}</strong>
            </div>
            <form
              novalidate
              @submit.prevent="savePrice"
            >
              <label for="price">YOUR PRICE <span>USD</span></label>
              <div class="input-wrap">
                <span>$</span><input
                  id="price"
                  v-model="price"
                  type="number"
                  min="1"
                  step="any"
                  placeholder="1.00"
                  :disabled="saving"
                >
              </div>
              <p class="hint">
                Minimum price is $1.00
              </p>
              <button
                class="save"
                type="submit"
                :disabled="saving"
              >
                {{ saving ? 'Updating…' : 'Update plot' }} <span>↗</span>
              </button>
            </form>
            <p class="note">
              Plot values reflect the combined influence of all prices set across the cemetery.
            </p>
          </template>
          <p
            v-else
            class="editor-copy"
          >
            Select a plot on the grid to set its price and discover its effect on the surrounding plots.
          </p>
          <p
            v-if="error"
            class="error"
            role="alert"
          >
            {{ error }}
          </p>
        </aside>
      </section>
      <footer><span>RE:BURN</span><span>EVERY MEMORY HAS A PLACE.</span></footer>
    </main>
  </div>
</template>

<style>
:root {
  font-family:Arial,sans-serif;
  color:#e4eadf;
  background:#101a15;
  font-synthesis:none
}
* {
  box-sizing:border-box
}
body {
  margin:0
}
button,input {
  font:inherit
}
.page {
  max-width:1500px;
  margin:auto;
  padding:0 6%
}
.page-header {
  max-width:1500px;
  margin:auto;
  padding:0 6%
}
.header {
  height:84px;
  border-bottom:1px solid #354239;
  display:flex;
  align-items:center;
  justify-content:space-between;
  gap:16px
}
.view-toggle {
  display:inline-flex;
  gap:6px;
  padding:4px;
  border-radius:999px;
  background:#18271d;
  border:1px solid #354239
}
.toggle-btn {
  border:0;
  background:transparent;
  color:#9caca0;
  border-radius:999px;
  padding:7px 14px;
  font-size:12px;
  font-weight:700;
  letter-spacing:.06em;
  cursor:pointer
}
.toggle-btn.active {
  background:#38b2ac;
  color:#0b1116
}
.toggle-btn:focus-visible {
  outline:3px solid #d6bd7a;
  outline-offset:2px
}
.brand {
  font-weight:700;
  letter-spacing:.12em;
  font-size:19px
}
.brand-mark,.accent {
  color:#cfb46f
}
.header-label,.eyebrow,.plot-count,.grid-footer,footer,label {
  font-size:10px;
  font-weight:700;
  letter-spacing:.15em
}
.header-label,.plot-count {
  color:#88998a
}
.intro {
  padding:70px 0 62px
}
.eyebrow {
  color:#b6a575;
  margin:0 0 16px
}
.intro h1 {
  font:normal clamp(45px,5.5vw,76px)/1.02 Georgia,serif;
  letter-spacing:-.025em;
  margin:0
}
.intro h1 em {
  color:#bdcaa9;
  font-weight:normal
}
.description,.editor-copy {
  color:#9caca0;
  font-size:15px;
  line-height:1.7;
  max-width:410px
}
.description {
  margin:24px 0 0
}
.workspace {
  display:grid;
  grid-template-columns:minmax(0,1fr) 300px;
  gap:24px;
  align-items:start
}
.grid-panel,.editor {
  background:#18271d;
  border:1px solid #344638;
  border-radius:8px;
  padding:30px
}
.section-heading {
  display:flex;
  align-items:end;
  justify-content:space-between;
  margin-bottom:24px
}
.section-heading .eyebrow {
  margin-bottom:8px
}
h2 {
  font:normal 26px Georgia,serif;
  margin:0
}
.grid-scroll {
  overflow-x:auto
}
.grid {
  display:grid;
  grid-template-columns:repeat(5,minmax(59px,1fr));
  gap:8px
}
.plot {
  min-width:0;
  overflow:hidden;
  text-overflow:ellipsis;
  white-space:nowrap;
  aspect-ratio:1;
  border:1px solid #526b54;
  background:#2b4132;
  color:#d8e4d7;
  border-radius:7px;
  cursor:pointer;
  font-size:clamp(10px,1.15vw,14px);
  font-weight:600
}
.plot:hover {
  background:#435e46
}
.plot.selected {
  background:#758c5c;
  border:2px solid #eff6e8;
  color:#fff
}
.plot:focus-visible,.save:focus-visible,.retry:focus-visible {
  outline:3px solid #d6bd7a;
  outline-offset:3px
}
.plot:disabled {
  cursor:wait
}
.grid-footer {
  color:#869889;
  display:flex;
  justify-content:space-between;
  margin-top:24px
}
.editor {
  min-height:370px
}
.editor h2 {
  font-size:29px
}
.editor-copy {
  margin:16px 0 28px;
  font-size:14px
}
.detail-row {
  border-top:1px solid #3c4b3e;
  display:flex;
  justify-content:space-between;
  padding:17px 0;
  font-size:13px;
  color:#9aab9c
}
.detail-row strong {
  min-width:0;
  overflow-wrap:anywhere;
  text-align:right;
  color:#e5eee1
}
form {
  margin-top:25px
}
label {
  display:flex;
  justify-content:space-between;
  color:#c8d5c5;
  margin-bottom:10px
}
label span {
  color:#819186
}
.input-wrap {
  border:1px solid #5d715e;
  border-radius:5px;
  display:flex;
  align-items:center;
  padding:0 14px;
  color:#a7b9a6
}
.input-wrap input {
  background:transparent;
  border:0;
  outline:0;
  color:#fff;
  width:100%;
  padding:15px 10px
}
.input-wrap:focus-within {
  outline:2px solid #d6bd7a
}
.hint,.note {
  color:#91a194;
  font-size:12px;
  line-height:1.6
}
.hint {
  margin:8px 0 20px
}
.save,.retry {
  border:0;
  border-radius:5px;
  background:#cdb36e;
  color:#172219;
  padding:15px;
  font-weight:700;
  cursor:pointer
}
.save {
  width:100%;
  display:flex;
  justify-content:space-between
}
.save:disabled {
  opacity:.6
}
.note {
  border-top:1px solid #3c4b3e;
  margin-top:28px;
  padding-top:20px
}
.error {
  color:#ffc6aa;
  font-size:13px;
  line-height:1.5
}
.status {
  color:#a6b6a7;
  padding:30px 0
}
footer {
  border-top:1px solid #354239;
  margin-top:80px;
  padding:28px 0;
  color:#819086;
  display:flex;
  justify-content:space-between
}
@media(max-width:900px) {
  .workspace {
  grid-template-columns:1fr
}
.editor {
  min-height:0
}
.intro {
  padding:50px 0
}
.grid-panel,.editor {
  padding:22px
}

}
@media(max-width:500px) {
  .page {
  padding:0 5%
}
.header-label {
  display:none
}
.grid {
  grid-template-columns:repeat(5,59px)
}
.plot-count {
  font-size:9px
}
.grid-footer {
  font-size:9px
}
.intro h1 {
  font-size:46px
}

}

</style>
