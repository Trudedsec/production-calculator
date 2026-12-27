// INFO: The Calculator panel inside Incremental Factory; it reads the current save and matches the game's theme.
(() => {
	const VERSION = /*VERSION*/'';
	const SERVER = `http://127.0.0.1:${/*PORT*/8765}`;
	const STORE = 'production-calculator';
	const DEFAULTS = {
		sync: true, mode: 'game', base: 'macro', tiers: {}, rate: 200, power: 'coal', headroom: 5,
		off: [], hotkey: 'C', corner: 'right', button: true, theme: 'game', update: true, product: 'drone',
		look: 'want', item: 'quartz', have: 256, recent: { want: [], have: [], both: [] },
	};
	// CODE_INTERACT: Mode colours, copied from the game's mode picker.
	const ACCENT = {
		macro: { dark: '#e0a860', light: '#9a6420' },
		infinite: { dark: '#6ab7ff', light: '#1f6fb8' },
		custom: { dark: '#b39ddb', light: '#6f52b0' },
	};
	const GROUND = {
		dark: { ground: '#171717', panel: '#1f1f1f', raised: '#262626', line: '#333', ink: '#e8e8e8', soft: '#a3a3a3' },
		light: { ground: '#ddd', panel: '#eee', raised: '#e6e6e6', line: '#bbb', ink: '#171717', soft: '#555' },
	};

	// INFO: The four tools: the button, what it answers, and how to use it.
	const TOOLS = {
		want: { button: 'Plan', title: 'Production Planner', about: 'Pick a product and a rate. You get the parcels to build, with a map of every link.' },
		both: { button: 'Check supply', title: 'Supply Check', about: 'Enter your supply and the product you want. You see whether it is enough, and the most it can make.' },
		have: { button: 'Show uses', title: 'Item Uses', about: 'Enter an item and its rate. You see everything that supply can keep running.' },
		analyze: { button: 'Analyze copy', title: 'Factory Analyzer', about: 'Find what holds back the parcels you already built.' },
	};
	const POWER_NAMES = { coal: 'Coal', solar: 'Solar', nuclear: 'Nuclear', own: 'Already built' };

	let settings = { ...DEFAULTS, ...JSON.parse(localStorage.getItem(STORE) || '{}') };
	let save = null;
	let choices = null;
	let job = null;
	let news = null;
	let updating = false;
	const before = window.productionCalculator;
	const life = new AbortController();
	const keep = () => localStorage.setItem(STORE, JSON.stringify(settings));

	const host = document.createElement('div');
	host.id = 'production-calculator';
	const root = host.attachShadow({ mode: 'open' });
	root.innerHTML = `
<style>
	:host { all: initial; --accent: #e0a860; --ground: #171717; --raised: #222; --line: #333; --ink: #e8e8e8; --soft: #a3a3a3;
		font: 13px "Segoe UI", system-ui, sans-serif; color: var(--ink); }
	* { box-sizing: border-box; }
	input[type=checkbox] { accent-color: var(--accent); }
	button, select, input { font: inherit; color: inherit; background: var(--raised); border: 1px solid var(--line); border-radius: 4px; padding: 4px 8px; }
	button { cursor: pointer; transition: border-color .15s, background .15s; }
	button:hover, select:hover, input:hover { border-color: var(--accent); }
	:focus-visible { outline: 2px solid var(--accent); outline-offset: 1px; }
	.primary { background: var(--accent); border-color: var(--accent); color: #171717; font-weight: 600; }
	#open { position: fixed; bottom: 12px; right: 12px; z-index: 2147483000; background: var(--ground); border-color: var(--accent);
		transition: opacity .2s, transform .2s; }
	#update[hidden] { display: none; }
	#open.left { right: auto; left: 12px; }
	#open[hidden] { display: none; }
	:host(.shown) #open { opacity: 0; transform: translateY(8px); pointer-events: none; }
	#panel { position: fixed; inset: 4vh 4vw; z-index: 2147483001; display: flex; flex-direction: column; overflow: hidden;
		background: var(--ground); border: 1px solid var(--line); border-top: 3px solid var(--accent); border-radius: 8px;
		box-shadow: 0 12px 48px #000b; opacity: 0; transform: translateY(12px) scale(.985); visibility: hidden;
		transition: opacity .2s ease, transform .2s ease, visibility 0s .2s, border-color .3s; }
	:host(.shown) #panel { opacity: 1; transform: none; visibility: visible; transition: opacity .2s ease, transform .2s ease, border-color .3s; }
	header, form { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; padding: 8px 10px; border-bottom: 1px solid var(--line); }
	header h2 { margin: 0; font-size: 15px; font-weight: 600; }
	#where { color: var(--soft); }
	#where b { color: var(--accent); font-weight: 600; transition: color .3s; }
	#badge { padding: 1px 7px; border-radius: 9px; background: none; color: var(--soft); font-size: 12px; font-variant-numeric: tabular-nums; }
	#badge:empty { display: none; }
	#badge.out { border-color: var(--accent); color: var(--accent); }
	#updates dl { display: grid; grid-template-columns: auto 1fr; gap: 4px 14px; margin: 0; }
	#updates dt { color: var(--soft); }
	#updates dd { margin: 0; text-align: right; font-variant-numeric: tabular-nums; }
	#state { padding: 6px 8px; border-left: 3px solid var(--line); background: var(--ground); border-radius: 0 4px 4px 0; line-height: 1.4; }
	#state.good { border-color: #4caf7d; }
	#state.out { border-color: var(--accent); }
	#state.bad { border-color: #ff8a7a; }
	#load { height: 6px; border-radius: 3px; background: var(--ground); overflow: hidden; }
	#load[hidden], #new[hidden], #install[hidden] { display: none; }
	#load i { display: block; width: 0; height: 100%; border-radius: 3px; background: var(--accent); transition: width .2s; }
	#updates .row { display: flex; gap: 6px; }
	#updates .row button { flex: 1; }
	#new summary { cursor: pointer; color: var(--soft); }
	#new ul { margin: 6px 0 0; padding-left: 18px; display: grid; gap: 5px; line-height: 1.4; }
	#releases { justify-self: start; padding: 0; border: 0; background: none; color: var(--accent); text-decoration: underline; }
	header .end { margin-left: auto; display: flex; gap: 6px; }
	#look { display: flex; gap: 2px; padding: 0 10px; border-bottom: 1px solid var(--line); }
	#look button { background: none; border: 0; border-bottom: 2px solid transparent; border-radius: 0; padding: 8px 12px; color: var(--soft); }
	#look button:hover { color: var(--ink); }
	#look [aria-selected=true] { color: var(--ink); border-bottom-color: var(--accent); font-weight: 600; }
	#ask { gap: 8px 14px; }
	#ask label { justify-content: flex-start; color: var(--soft); }
	#ask label > *, #ask .unit { color: var(--ink); }
	#ask .unit { color: var(--soft); margin-left: -2px; }
	#rate, #have { width: 80px; text-align: right; }
	#ask [data-in] { display: none; }
	#ask[data-look=want] [data-in~=want], #ask[data-look=have] [data-in~=have], #ask[data-look=both] [data-in~=both], #ask[data-look=analyze] [data-in~=analyze] { display: flex; }
	.pick { position: relative; display: inline-block; }
	.pick > img { position: absolute; left: 6px; top: 50%; width: 20px; height: 20px; transform: translateY(-50%); pointer-events: none; }
	.pick input { width: 210px; padding-left: 32px; }
	.pick ul { position: absolute; z-index: 5; top: calc(100% + 4px); left: 0; width: 300px; max-height: min(60vh, 460px); overflow: auto; margin: 0; padding: 4px;
		list-style: none; background: var(--raised); border: 1px solid var(--accent); border-radius: 6px; box-shadow: 0 8px 28px #0009; }
	.pick ul[hidden] { display: none; }
	.pick li { display: flex; align-items: center; gap: 8px; padding: 4px 8px; border-radius: 4px; cursor: pointer; color: var(--ink); }
	.pick li img { width: 20px; height: 20px; }
	.pick li.group { position: sticky; top: -4px; padding: 8px 8px 3px; background: var(--raised); color: var(--soft); font-size: 11px; font-weight: 600; cursor: default; }
	.pick li[aria-selected=true] { background: var(--line); }
	.pick li.ahead { opacity: .65; }
	.pick li small { margin-left: auto; color: var(--soft); text-align: right; }
	.step { display: inline-flex; }
	.step button { padding: 4px 7px; color: var(--soft); }
	.step button:first-child { border-radius: 4px 0 0 4px; border-right: 0; }
	.step button:last-child { border-radius: 0 4px 4px 0; }
	button:disabled { opacity: .5; cursor: default; }
	#note { padding: 7px 12px; color: var(--soft); border-bottom: 1px solid var(--line); }
	#note:empty { display: none; }
	#note.bad { color: #ff8a7a; }
	.body { position: relative; flex: 1; display: flex; min-height: 0; }
	iframe { position: absolute; inset: 0; width: 100%; height: 100%; border: 0; opacity: 0; visibility: hidden; transition: opacity .25s; }
	iframe.ready.on { opacity: 1; visibility: inherit; }
	#start, #busy { position: absolute; inset: 0; overflow: auto; display: grid; place-content: center; justify-items: center; gap: 14px; padding: 24px; text-align: center; background: var(--ground); }
	#start[hidden], #busy[hidden] { display: none; }
	#start h3, #busy h3 { display: flex; align-items: center; justify-content: center; gap: 10px; margin: 0; font-size: 22px; font-weight: 600; }
	#busy h3 img { width: 32px; height: 32px; }
	#start p { margin: 0; max-width: 560px; color: var(--soft); font-size: 14px; text-wrap: balance; line-height: 1.5; }
	#start ol { display: flex; flex-wrap: wrap; justify-content: center; gap: 10px; margin: 4px 0 0; padding: 0; list-style: none; counter-reset: n; }
	#start li { counter-increment: n; width: 190px; padding: 14px 12px; background: var(--raised); border: 1px solid var(--line); border-radius: 8px; line-height: 1.45; }
	#start li::before { content: counter(n); display: block; margin-bottom: 4px; color: var(--accent); font-size: 18px; font-weight: 600; }
	#start li.done { border-color: var(--accent); }
	#start small { color: var(--soft); font-size: 12px; margin-bottom: -6px; }
	.recent { display: flex; flex-wrap: wrap; justify-content: center; gap: 8px; max-width: 640px; }
	.recent button { display: flex; align-items: center; gap: 7px; padding: 6px 12px 6px 8px; border-radius: 6px; }
	.recent img { width: 22px; height: 22px; }
	.recent span { color: var(--soft); }
	#steps { display: grid; gap: 6px; margin: 0; padding: 0; list-style: none; width: 260px; text-align: left; font-size: 14px; color: var(--soft); }
	#steps:empty { display: none; }
	#steps li::before { content: ''; display: inline-block; width: 10px; height: 10px; margin-right: 10px; border: 2px solid var(--line); border-radius: 50%; vertical-align: -1px; }
	#steps li.done { color: var(--ink); }
	#steps li.done::before { background: var(--accent); border-color: var(--accent); }
	#steps li.now { color: var(--ink); font-weight: 600; }
	#steps li.now::before { border-color: var(--accent) var(--line) var(--line); animation: turn .9s linear infinite; }
	#bar { width: 260px; height: 8px; border-radius: 4px; background: var(--raised); overflow: hidden; }
	#bar i { display: block; height: 100%; border-radius: 4px; background: var(--accent); transition: width .3s; }
	#time { color: var(--soft); font-variant-numeric: tabular-nums; }
	@keyframes turn { to { transform: rotate(360deg); } }
	#settings { display: block; position: absolute; inset: 0 0 0 auto; width: min(360px, 100%); overflow: auto; padding: 12px 14px;
		background: var(--raised); border-left: 1px solid var(--line); transform: translateX(100%); transition: transform .2s ease; }
	#settings.shown { transform: none; }
	fieldset { border: 1px solid var(--line); border-radius: 6px; margin: 0 0 12px; padding: 8px 10px; display: grid; gap: 6px; }
	legend { color: var(--soft); padding: 0 4px; }
	label { display: flex; gap: 6px; align-items: center; justify-content: space-between; }
	label.box { justify-content: flex-start; }
	label input[type=number] { width: 80px; }
	#custom[hidden] { display: none; }
	#switches, #tiers { display: grid; gap: 6px; }
	#switches b { margin-top: 4px; color: var(--soft); font-size: 12px; font-weight: 600; }
	@media (prefers-reduced-motion: reduce) { *, #panel, :host(.shown) #panel { transition: none !important; } #steps li.now::before { animation: none; } }
</style>
<button id="open" title="Production Calculator">Calculator</button>
<div id="panel" role="dialog" aria-label="Production Calculator">
	<header>
		<h2>Production Calculator</h2>
		<button id="badge" type="button" title="Version and updates"></button>
		<span id="where"></span>
		<span class="end">
			<button id="update" class="primary" type="button" hidden></button>
			<button id="sync" type="button" title="Read the save again">Sync</button>
			<button id="gear" type="button" aria-expanded="false">Settings</button>
			<button id="close" type="button">Close</button>
		</span>
	</header>
	<div id="look" role="tablist" aria-label="Tools">
		<button type="button" role="tab" data-look="want" title="Plan the factory for a production rate">Production Planner</button>
		<button type="button" role="tab" data-look="both" title="Does your supply cover a production rate?">Supply Check</button>
		<button type="button" role="tab" data-look="have" title="Everything an item can be used for">Item Uses</button>
		<button type="button" role="tab" data-look="analyze" title="Find what holds back parcels you copied">Factory Analyzer</button>
	</div>
	<form id="ask">
		<label data-in="have both">Supply <span class="pick" id="item"></span></label>
		<span data-in="have both"><input id="have" type="number" min="0" step="any" aria-label="Supply per tick"></span><span class="unit" data-in="have both">/t</span><span class="step" data-in="have both"><button type="button" data-times="0.5" data-for="have" title="Half the rate">÷2</button><button type="button" data-times="2" data-for="have" title="Double the rate">×2</button></span>
		<label data-in="want both">Product <span class="pick" id="product"></span></label>
		<span data-in="want both"><input id="rate" type="number" min="0" step="any" aria-label="Production per tick"></span><span class="unit" data-in="want both">/t</span><span class="step" data-in="want both"><button type="button" data-times="0.5" data-for="rate" title="Half the rate">÷2</button><button type="button" data-times="2" data-for="rate" title="Double the rate">×2</button></span>
		<label data-in="want">Power <select id="power"></select></label>
		<span data-in="analyze" id="copied">Select parcels in the game, Ctrl+C, then Ctrl+V here</span>
		<button id="plan" class="primary" type="submit">Plan</button>
	</form>
	<div id="note" role="status"></div>
	<div class="body">
		<iframe data-look="want" title="Plans"></iframe><iframe data-look="both" title="Supply Check"></iframe><iframe data-look="have" title="Item Uses"></iframe><iframe data-look="analyze" title="Factory Analyzer"></iframe>
		<div id="start"></div>
		<div id="busy" hidden><h3></h3><div id="bar"><i></i></div><ul id="steps"></ul><span id="time"></span><button id="stop" type="button">Stop</button></div>
		<form id="settings">
			<fieldset><legend>Game</legend>
				<label class="box"><input type="checkbox" name="sync">Use the research in my save</label>
				<label>Mode <select name="mode"></select></label>
				<label>Theme <select name="theme">
					<option value="game">Follow the game</option><option value="dark">Dark</option><option value="light">Light</option>
				</select></label>
			</fieldset>
			<fieldset id="custom"><legend>Custom research</legend>
				<label>Rules from <select name="base"><option value="macro">Factory Empire</option><option value="infinite">Infinite</option></select></label>
				<span id="tiers"></span>
			</fieldset>
			<fieldset><legend>Plans</legend>
				<label>Default rate <input type="number" name="rate" min="0" step="any"></label>
				<label title="Extra room every step keeps above its demand">Headroom % <input type="number" name="headroom" min="0" step="1"></label>
				<span id="switches"></span>
			</fieldset>
			<fieldset><legend>Window</legend>
				<label>Open with Alt + <input name="hotkey" maxlength="1" size="2"></label>
				<label class="box"><input type="checkbox" name="button">Show the Calculator button</label>
				<label>Button corner <select name="corner"><option value="right">Bottom right</option><option value="left">Bottom left</option></select></label>
			</fieldset>
			<fieldset id="updates"><legend>Updates</legend>
				<dl><dt>Installed</dt><dd id="version"></dd><dt>Newest on GitHub</dt><dd id="newest"></dd><dt>Last checked</dt><dd id="checked"></dd></dl>
				<div id="state" role="status"></div>
				<div id="load" hidden><i></i></div>
				<div class="row"><button type="button" id="check">Check for updates</button><button type="button" id="install" class="primary" hidden></button></div>
				<details id="new" hidden><summary></summary><ul></ul></details>
				<button type="button" id="releases">All versions on GitHub</button>
				<label class="box" title="Only while the panel is unused, so it never closes a plan you have open"><input type="checkbox" name="update">Install new versions by itself</label>
			</fieldset>
			<button type="button" id="reset">Back to defaults</button>
		</form>
	</div>
</div>`;

	const $ = (id) => root.getElementById(id);
	const field = (name) => $('settings').elements[name];
	const note = (text, bad = false) => {
		$('note').textContent = text;
		$('note').className = bad ? 'bad' : '';
	};
	const fail = (error) => note(error.message, true);
	const frames = Object.fromEntries([...root.querySelectorAll('iframe')].map((frame) => [frame.dataset.look, frame]));
	const words = (name) => name.replaceAll('_', ' ').replace(/\b[a-z]/g, (first) => first.toUpperCase());
	const make = (tag, props = {}, ...inside) => {
		const made = Object.assign(document.createElement(tag), props);
		made.append(...inside);
		return made;
	};

	// INFO: An item picker you can type in: it lists items by group, finds them by any part of the name, and says what research an item still needs.
	function picker(id) {
		const box = $(id);
		box.innerHTML = `<img alt="" hidden><input role="combobox" autocomplete="off" spellcheck="false" aria-expanded="false" aria-controls="${id}-list" aria-autocomplete="list" placeholder="Type an item"><ul id="${id}-list" role="listbox" hidden></ul>`;
		const [image, input, list] = box.children;
		let items = [];
		let chosen = null;
		let at = -1;
		const rows = () => [...list.querySelectorAll('[role=option]')];
		const picture = (img, item) => {
			img.hidden = !item;
			if (item) img.src = `/assets/${item.icon}`;
			img.onerror = () => { img.style.visibility = 'hidden'; };
			img.onload = () => { img.style.visibility = ''; };
		};
		const show = (item) => {
			chosen = item ?? null;
			input.value = item?.name ?? '';
			picture(image, item);
		};
		const close = () => {
			list.hidden = true;
			input.setAttribute('aria-expanded', false);
			input.removeAttribute('aria-activedescendant');
		};
		const mark = (place) => {
			const options = rows();
			at = options.length ? (place + options.length) % options.length : -1;
			options.forEach((option, index) => option.setAttribute('aria-selected', index === at));
			if (at < 0) return;
			input.setAttribute('aria-activedescendant', options[at].id);
			options[at].scrollIntoView({ block: 'nearest' });
		};
		const open = (typed = '') => {
			const words = typed.toLowerCase().split(/\s+/).filter(Boolean);
			const fits = items.filter((item) => words.every((word) => item.name.toLowerCase().includes(word)));
			const starts = (item) => words.length && item.name.toLowerCase().startsWith(words[0]);
			const found = words.length ? [...fits.filter(starts), ...fits.filter((item) => !starts(item))] : fits;
			let group = null;
			list.replaceChildren(...found.flatMap((item) => {
				const row = document.createElement('li');
				Object.assign(row, { id: `${id}-${item.id}`, role: 'option' });
				row.dataset.id = item.id;
				row.classList.toggle('ahead', Boolean(item.needs));
				const img = Object.assign(document.createElement('img'), { alt: '' });
				picture(img, item);
				row.append(img, item.name);
				if (item.needs) row.append(Object.assign(document.createElement('small'), { textContent: item.needs }));
				if (words.length || item.group === group) return [row];
				group = item.group;
				return [Object.assign(document.createElement('li'), { className: 'group', role: 'presentation', textContent: group }), row];
			}));
			if (!found.length) list.append(Object.assign(document.createElement('li'), { className: 'group', textContent: 'No item with that name' }));
			list.hidden = false;
			input.setAttribute('aria-expanded', true);
			mark(words.length ? 0 : Math.max(0, found.indexOf(chosen)));
		};
		const take = (option) => {
			const item = items.find((one) => one.id === option?.dataset.id);
			if (!item) return;
			show(item);
			close();
		};
		input.onfocus = () => input.select();
		input.onclick = () => list.hidden && open();
		input.oninput = () => open(input.value);
		input.onblur = () => {
			const typed = input.value.trim().toLowerCase();
			show(items.find((item) => item.name.toLowerCase() === typed) ?? chosen);
			close();
		};
		input.onkeydown = (event) => {
			const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
			if (step) {
				event.preventDefault();
				if (list.hidden) open();
				else mark(at + step);
			} else if (event.key === 'Enter' && !list.hidden) {
				event.preventDefault();
				take(rows()[at]);
			} else if (event.key === 'Escape' && !list.hidden) {
				event.stopPropagation();
				show(chosen);
				close();
			}
		};
		list.onmousedown = (event) => {
			event.preventDefault();
			take(event.target.closest('[role=option]'));
		};
		return {
			get value() { return chosen?.id ?? ''; },
			set value(wanted) { show(items.find((item) => item.id === wanted) ?? chosen); },
			focus: () => input.focus(),
			fill(all, wanted) {
				items = all;
				const ready = all.filter((item) => !item.needs);
				show(all.find((item) => item.id === wanted) ?? ready[0] ?? all[0]);
			},
		};
	}
	const product = picker('product');
	const supplied = picker('item');
	const gameMode = () => save?.mode || new URL(location.href).searchParams.get('mode') || 'macro';
	const mode = () => (settings.mode === 'game' ? gameMode() : settings.mode);

	// CODE_INTERACT: Finds the current save: the newer of the active save and the latest autosave.
	function readSave() {
		return new Promise((resolve) => {
			const opening = indexedDB.open('gameStatesDB');
			opening.onupgradeneeded = () => opening.transaction.abort();
			opening.onerror = () => resolve(null);
			opening.onsuccess = () => {
				const db = opening.result;
				if (!db.objectStoreNames.contains('local')) return resolve(null);
				const reading = db.transaction(['local', 'gameStates']);
				const local = reading.objectStore('local');
				const rows = reading.objectStore('gameStates');
				const found = [];
				for (const pointer of ['activeGameStateId', 'autosavePointer']) {
					local.get(pointer).onsuccess = (event) => {
						const id = event.target.result?.state;
						if (id) rows.get(id).onsuccess = (got) => got.target.result && found.push(got.target.result);
					};
				}
				reading.oncomplete = () => {
					db.close();
					const row = found.sort((a, b) => (b.manifest?.timestamp ?? 0) - (a.manifest?.timestamp ?? 0))[0];
					if (!row) return resolve(null);
					const sections = row.sections ?? {};
					const done = sections.research?.researchData ?? sections.legacy?.researchData ?? row.researchData ?? [];
					resolve({
						name: row.manifest?.name ?? row.name ?? 'Autosave',
						mode: row.manifest?.gameMode ?? row.gameMode ?? 'macro',
						time: row.manifest?.timestamp ?? row.timestamp,
						research: done.filter(([, value]) => value).map(([id]) => id),
						sources: sections.sources?.sourceState ?? row.sourceState ?? {},
					});
				};
				reading.onerror = () => resolve(null);
			};
		});
	}

	// CODE_INTERACT: Matches the panel to the game's light or dark theme and the mode colour.
	function dress() {
		const theme = settings.theme === 'game' ? (document.documentElement.dataset.theme === 'light' ? 'light' : 'dark') : settings.theme;
		const colours = { ...GROUND[theme], accent: ACCENT[mode()]?.[theme] ?? ACCENT.macro[theme] };
		const pages = Object.values(frames).map((frame) => frame.contentDocument?.documentElement).filter(Boolean);
		host.style.colorScheme = theme;
		for (const page of pages) page.setAttribute('data-theme', theme);
		for (const [name, value] of Object.entries(colours)) {
			for (const { style } of [host, ...pages]) style.setProperty(`--${name}`, value);
		}
		$('open').hidden = !settings.button;
		$('open').classList.toggle('left', settings.corner === 'left');
	}

	function query(extra = {}) {
		const ask = { mode: mode(), headroom: settings.headroom, ...extra };
		if (ask.mode === 'custom') {
			ask.base = settings.base;
			ask.tiers = Object.entries(settings.tiers).map(([name, tier]) => `${name}:${tier}`).join(',');
		} else if (settings.sync && save) {
			ask.research = save.research.join(',');
		}
		const switches = choices?.switches ?? [];
		ask.off = settings.off.filter((name) => switches.includes(name)).join(',');
		return new URLSearchParams(ask);
	}

	async function ask(path, signal) {
		let reply;
		try {
			reply = await fetch(SERVER + path, { signal });
		} catch {
			throw new Error('The calculator is not running. Start it with: .venv\\Scripts\\python.exe mod.py');
		}
		if (!reply.ok) throw new Error((await reply.json()).error);
		return reply;
	}

	function where() {
		const name = choices.modes.find((one) => one.id === mode())?.name ?? choices.mode;
		const source = mode() === 'custom' ? `on ${choices.mode} rules, every research`
			: settings.sync && save ? `${choices.synced.research} research from "${save.name}"${save.time ? `, saved ${new Date(save.time).toLocaleTimeString()}` : ''}`
				: 'every research';
		$('where').innerHTML = `<b></b> · <span></span>`;
		$('where').querySelector('b').textContent = name;
		$('where').querySelector('span').textContent = source;
	}

	function fill() {
		product.fill(choices.products, settings.product);
		supplied.fill(choices.items.map((item) => ({ ...item, needs: '' })), settings.item);
		$('rate').value ||= settings.rate;
		$('have').value ||= settings.have;
		look(settings.look);
		$('power').replaceChildren(...choices.power.map((name) => new Option(POWER_NAMES[name] ?? name, name, false, name === settings.power)));

		field('mode').replaceChildren(new Option(`Follow the game (${choices.modes.find((one) => one.id === gameMode())?.name ?? gameMode()})`, 'game'),
			...choices.modes.map((one) => new Option(one.name, one.id)));
		for (const name of ['sync', 'button', 'update']) field(name).checked = settings[name];
		field('sync').disabled = mode() === 'custom';
		for (const name of ['mode', 'theme', 'base', 'rate', 'headroom', 'hotkey', 'corner']) field(name).value = settings[name];
		$('custom').hidden = mode() !== 'custom';
		$('tiers').replaceChildren(...Object.entries(choices.tiers).filter(([, top]) => top > 0).map(([name, top]) => {
			const label = document.createElement('label');
			label.textContent = words(name);
			const dial = Object.assign(document.createElement('input'), { type: 'number', min: 0, max: top, step: 1, name: `tier:${name}` });
			dial.value = Math.min(settings.tiers[name] ?? top, top);
			label.append(dial);
			return label;
		}));
		$('switches').replaceChildren(...['beacon', 'parcel', 'link'].flatMap((kind) => {
			const names = choices.switches.filter((name) => choices.kinds[name] === kind);
			return names.length ? [make('b', { textContent: `${words(kind)}s` }), ...names.map((name) => make('label', { className: 'box' },
				make('input', { type: 'checkbox', name: `use:${name}`, checked: !settings.off.includes(name) }), kind === 'parcel' ? `${words(name)} Parcel` : words(name)))] : [];
		}));
		where();
		dress();
	}

	async function load(resync = false) {
		note('Reading your save...');
		if (resync || !save) save = settings.sync ? await readSave() : null;
		dress();
		choices = await (await ask(`/choices?${query()}`)).json();
		fill();
		note(before && !welcomed ? `Updated to version ${news?.version ?? ''}.` : settings.sync && !save && mode() !== 'custom' ? 'No save found yet, so every research counts.' : '');
		welcomed = true;
	}

	// INFO: Switches the form between the planner, the supply check, item uses and the analyzer.
	function look(kind) {
		if (kind !== settings.look && $('note').className === 'bad') note('');
		settings.look = kind;
		for (const tab of $('look').children) tab.setAttribute('aria-selected', tab.dataset.look === kind);
		$('ask').dataset.look = kind;
		$('plan').textContent = TOOLS[kind].button;
		show();
	}

	// INFO: Shows the chosen tool's own result, its progress, or its start screen.
	function show() {
		const kind = settings.look, ready = frames[kind].classList.contains('ready');
		for (const [name, frame] of Object.entries(frames)) frame.classList.toggle('on', name === kind);
		$('busy').hidden = job?.look !== kind;
		$('start').hidden = ready || job?.look === kind;
		if (!$('start').hidden) start(kind);
	}

	// INFO: What a tool does, how to begin, and the last things asked from it.
	function start(kind) {
		const parts = [make('h3', { textContent: TOOLS[kind].title }), make('p', { textContent: TOOLS[kind].about })];
		if (kind === 'analyze') {
			parts.push(make('ol', {}, ...['Select parcels in the game', clipboard ? `Copied ${counted(clipboard.parcels.length)}` : 'Press Ctrl+C (needs Blueprint research)', 'Press Ctrl+V here']
				.map((textContent, place) => make('li', { textContent, className: clipboard && place < 2 ? 'done' : '' }))));
		}
		const known = new Map((choices?.items ?? []).map((item) => [item.id, item]));
		const recent = (settings.recent[kind] ?? []).filter((one) => [one.item, one.product].every((id) => !id || known.has(id)));
		const thing = (id, rate) => [make('img', { alt: '', src: `/assets/${known.get(id).icon}` }), `${known.get(id).name} ${Number(rate).toLocaleString('en-US')}/t`];
		if (recent.length) {
			parts.push(make('small', { textContent: 'Recent' }), make('div', { className: 'recent' }, ...recent.map((one) => make('button', { type: 'button', onclick: () => again(kind, one) },
				...(one.item ? thing(one.item, one.have) : []), ...(one.item && one.product ? [make('span', { textContent: '→' })] : []), ...(one.product ? thing(one.product, one.rate) : [])))));
		}
		$('start').replaceChildren(...parts);
	}
	const counted = (count) => `${count} parcel${count === 1 ? '' : 's'}`;

	function again(kind, one) {
		if (job) return;
		if (one.item) supplied.value = one.item;
		if (one.product) product.value = one.product;
		if (one.have) $('have').value = one.have;
		if (one.rate) $('rate').value = one.rate;
		if (one.power && [...$('power').options].some((option) => option.value === one.power)) $('power').value = one.power;
		look(kind);
		plan();
	}

	function remember(kind) {
		if (kind === 'analyze') return;
		const one = {
			want: { product: settings.product, rate: $('rate').value, power: settings.power },
			have: { item: settings.item, have: $('have').value },
			both: { item: settings.item, have: $('have').value, product: settings.product, rate: $('rate').value },
		}[kind];
		const others = (settings.recent[kind] ?? []).filter((old) => JSON.stringify(old) !== JSON.stringify(one));
		settings.recent = { ...settings.recent, [kind]: [one, ...others].slice(0, 6) };
		keep();
	}

	// CODE_INTERACT: Asks the calculator which steps of the plan are done until the answer is in.
	async function follow(mine) {
		const began = Date.now();
		$('busy').querySelector('h3').replaceChildren(...mine.title);
		$('steps').replaceChildren();
		$('bar').hidden = $('stop').hidden = mine.look !== 'want';
		$('bar').firstChild.style.width = '0';
		while (job === mine) {
			$('time').textContent = `${Math.round((Date.now() - began) / 1000)} s`;
			if (mine.look === 'want') {
				const { steps, done } = await fetch(`${SERVER}/progress?job=${mine.id}`).then((reply) => reply.json()).catch(() => ({ steps: [], done: [] }));
				if (job !== mine) return;
				const now = steps.find((name) => !done.includes(name));
				$('bar').firstChild.style.width = `${steps.length ? done.length / steps.length * 100 : 0}%`;
				$('steps').replaceChildren(...steps.map((name) => make('li', { textContent: name, className: done.includes(name) ? 'done' : name === now ? 'now' : '' })));
			}
			await new Promise((resolve) => setTimeout(resolve, 300));
		}
	}

	async function plan(event) {
		event?.preventDefault();
		Object.assign(settings, { product: product.value, power: $('power').value, item: supplied.value, have: Number($('have').value) });
		keep();
		if (job) return;
		const kind = settings.look, id = `${Date.now()}${Math.random()}`, stop = new AbortController();
		const asking = {
			want: () => `/plan?${query({ product: settings.product, rate: $('rate').value, power: settings.power, job: id })}`,
			have: () => `/reach?${query({ item: settings.item, have: $('have').value })}`,
			both: () => `/reach?${query({ item: settings.item, have: $('have').value, product: settings.product, rate: $('rate').value })}`,
		}[kind];
		const shownItem = choices?.items.find((item) => item.id === (kind === 'have' ? settings.item : settings.product));
		const title = kind === 'analyze' || !shownItem ? [TOOLS[kind].title]
			: [make('img', { alt: '', src: `/assets/${shownItem.icon}` }), `${shownItem.name} ${Number($(kind === 'have' ? 'have' : 'rate').value).toLocaleString('en-US')}/t`];
		const mine = job = { look: kind, id, stop, title };
		$('plan').disabled = true;
		note('');
		show();
		follow(mine);
		try {
			const page = kind === 'analyze' ? await analyze() : await (await ask(asking(), stop.signal)).text();
			if (job !== mine) return;
			const frame = frames[kind];
			frame.onload = () => {
				dress();
				frame.classList.add('ready');
				show();
			};
			frame.srcdoc = page;
			remember(kind);
		} catch (error) {
			if (job === mine) fail(error);
		} finally {
			if (job === mine) finish();
		}
	}

	function finish() {
		job = null;
		$('plan').disabled = false;
		show();
	}

	// CODE_INTERACT: Sends the copied parcels to the calculator, with each linked Source's rank from the save.
	async function analyze() {
		if (!clipboard) throw new Error('Nothing copied yet. Select parcels in the game and press Ctrl+C (it needs the Blueprint research, like the game\'s own copy).');
		const sources = Object.values((await readSave())?.sources ?? {});
		const outside = Object.fromEntries(Object.entries(clipboard.outside).map(([id, end]) => {
			const source = sources.find((one) => one?.parcelId === id);
			return [id, source ? { ...end, rung: source.rungId ?? null, awake: Boolean(source.awake) } : end];
		}));
		let reply;
		try {
			reply = await fetch(`${SERVER}/analyze?${query()}`, {
				method: 'POST', headers: { 'Content-Type': 'text/plain' },
				body: JSON.stringify({ mode: clipboard.mode, save: save?.name ?? '', ...clipboard, outside }),
			});
		} catch {
			throw new Error('The calculator is not running. Start it with: .venv\\Scripts\\python.exe mod.py');
		}
		if (!reply.ok) throw new Error((await reply.json()).error);
		return reply.text();
	}

	// CODE_INTERACT: On Ctrl+C, briefly watches which parcels and links the game copies and keeps the same copy for the calculator.
	let clipboard = null;
	let welcomed = false;
	const isParcel = (found) => found !== null && typeof found === 'object' && typeof found.id === 'string' && typeof found.parcelType === 'string' && 'maxBuildings' in found;
	const isLink = (found) => found !== null && typeof found === 'object' && 'source' in found && 'target' in found && 'sourceHandle' in found;
	function watchCopy(event) {
		if (!(event.ctrlKey || event.metaKey) || event.key?.toLowerCase() !== 'c' || event.repeat || event.composedPath().includes(host)) return;
		const { get } = Map.prototype;
		const { filter } = Array.prototype;
		const parcels = new Map();
		const maps = new Set();
		let links = null;
		const done = () => {
			if (Map.prototype.get !== get) Map.prototype.get = get;
			if (Array.prototype.filter !== filter) Array.prototype.filter = filter;
		};
		Map.prototype.get = function (key) {
			const found = get.call(this, key);
			if (isParcel(found) && found.id === key) {
				parcels.set(key, found);
				maps.add(this);
			}
			return found;
		};
		Array.prototype.filter = function (...args) {
			const kept = filter.apply(this, args);
			if (links === null && parcels.size && (this.length === 0 || isLink(this[0]))) {
				links = kept;
				done();
			}
			return kept;
		};
		setTimeout(() => {
			done();
			const copied = [...parcels.values()];
			if (links === null || !copied.length || copied.some((parcel) => parcel.HQ || parcel.parcelType === 'source')) return;
			const lookup = (id) => [...maps].map((map) => get.call(map, id)).find(Boolean);
			clipboard = snapshot(copied, links, lookup);
			$('copied').textContent = `${counted(copied.length)} copied: Ctrl+V here to analyze`;
			show();
		}, 0);
	}

	function snapshot(copied, links, lookup) {
		const ids = new Set(copied.map((parcel) => parcel.id));
		const order = (parcel) => {
			const counts = new Map();
			for (const group of [parcel.buildings, parcel.plannedBuildings]) {
				for (const [building, count] of Object.entries(group ?? {})) if (count > 0) counts.set(building, (counts.get(building) ?? 0) + count);
			}
			return [...counts];
		};
		const outside = {};
		for (const link of links) {
			for (const end of [link.source, link.target]) {
				if (ids.has(end) || end in outside) continue;
				const other = lookup(end);
				outside[end] = { name: other?.name ?? end, type: other?.parcelType ?? 'unknown', x: other?.x, y: other?.y, storage: other?.maxResources };
			}
		}
		return {
			mode: gameMode(),
			parcels: copied.map((parcel) => ({
				id: parcel.id, name: parcel.name, type: parcel.parcelType, slots: parcel.maxBuildings, links: parcel.maxConnections,
				storage: parcel.maxResources, split: parcel.splitPolicy, buildings: order(parcel), ghost: Boolean(parcel.ghostMode),
				x: parcel.x, y: parcel.y,
			})),
			links: links.map((link) => ({ source: link.source, target: link.target, item: link.sourceHandle, lanes: link.data?.patchCableLanes })),
			outside,
		};
	}
	addEventListener('keydown', watchCopy, { capture: true, signal: life.signal });

	function change(event) {
		const input = event.target;
		const [kind, name] = input.name.split(':');
		if (kind === 'tier') settings.tiers[name] = Number(input.value);
		else if (kind === 'use') settings.off = input.checked ? settings.off.filter((one) => one !== name) : [...settings.off, name];
		else if (input.type === 'checkbox') settings[kind] = input.checked;
		else if (kind === 'hotkey') settings.hotkey = input.value.toUpperCase() || DEFAULTS.hotkey;
		else settings[kind] = input.type === 'number' ? Number(input.value) : input.value;
		keep();
		if (['mode', 'base', 'sync'].includes(kind)) load(kind === 'sync').catch(fail);
		else dress();
		if (['tier', 'use', 'headroom'].includes(kind) && Object.values(frames).some((frame) => frame.classList.contains('ready'))) note('Settings changed. Plan again to use them.');
	}

	// CODE_INTERACT: Looks for a newer version; it installs by itself while the panel is unused, otherwise the button waits.
	const unused = () => !shown() && !job && !clipboard && !Object.values(frames).some((frame) => frame.classList.contains('ready'));
	async function lookForUpdate(now = false) {
		if (updating) return;
		$('check').disabled = true;
		$('state').textContent = 'Asking GitHub for the newest version...';
		news = await fetch(`${SERVER}/update${now ? '?now=1' : ''}`).then((reply) => reply.json()).catch(() => null);
		$('check').disabled = false;
		tell();
		if (settings.update && news?.latest && news.can && !news.failed && unused()) update(true).catch(() => {});
	}

	const megabytes = (bytes) => (bytes / 1048576).toFixed(1);

	// INFO: Shows which version runs, which is the newest, and what the updater is doing.
	function tell(doing = '') {
		const { version = VERSION, latest = '', newest = '', can, failed, phase, error, got = 0, size = 0, checked, notes = [] } = news ?? {};
		const [text, look] = doing ? [doing, 'out']
			: !news ? ["The calculator's window isn't answering, so updates can't be checked.", 'bad']
				: phase === 'downloading' ? [size ? `Downloading version ${latest}: ${megabytes(got)} of ${megabytes(size)} MB` : `Downloading version ${latest}...`, 'out']
					: phase === 'verifying' ? [`Checking that version ${latest} is exactly the file on GitHub...`, 'out']
						: failed || phase === 'failed' || phase === 'offline' ? [error || `Version ${latest} didn't start here, so you still have version ${version}.`, 'bad']
							: latest && !can ? [`Version ${latest} is out. This calculator runs from its code: get it with git pull, then start mod.py again.`, 'out']
								: latest ? [`Version ${latest} is out. It takes a few seconds, and the game keeps running.`, 'out']
									: ['You have the newest version.', 'good'];
		$('state').textContent = text;
		$('state').className = look;
		$('version').textContent = version;
		$('newest').textContent = newest || '-';
		$('checked').textContent = checked ? new Date(checked * 1000).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : 'Not yet';
		$('badge').textContent = version ? `v${version}` : '';
		$('badge').className = latest ? 'out' : '';
		$('badge').title = latest ? `Version ${latest} is out` : 'Version and updates';
		$('open').title = `Production Calculator ${version}`.trim();
		$('load').hidden = !updating;
		$('load').firstChild.style.width = phase === 'downloading' && size ? `${got / size * 100}%` : phase === 'downloading' ? '0' : '100%';
		$('update').hidden = !latest;
		$('update').textContent = can ? `Update to ${latest}` : `Version ${latest} is out`;
		$('install').hidden = !latest || !can;
		$('install').textContent = failed || phase === 'failed' ? `Try ${latest} again` : `Update to ${latest}`;
		$('new').hidden = !notes.length;
		$('new').firstChild.textContent = `What's new in ${newest}`;
		$('new').lastChild.replaceChildren(...notes.map((line) => make('li', { textContent: line })));
	}

	// CODE_INTERACT: Downloads and starts the new version; the bar follows what the calculator says it has.
	async function update(alone = false) {
		if (updating || !news?.latest) return;
		if (!news.can) return note('This calculator runs from its code. Get the new version with git pull, then start mod.py again.');
		if (job) return note('Wait until this is done, or press Stop, then update.');
		const { latest } = news;
		updating = true;
		$('update').disabled = $('install').disabled = $('check').disabled = true;
		let loading = true;
		const watch = async () => {
			while (loading) {
				const status = await fetch(`${SERVER}/update/status`).then((reply) => reply.json()).catch(() => null);
				if (!loading) return;
				if (status) news = status;
				tell();
				await new Promise((resolve) => setTimeout(resolve, 200));
			}
		};
		let said = '';
		try {
			console.info(`[Production Calculator ${VERSION}] Downloading version ${latest}`);
			note(`Downloading version ${latest}...`);
			watch();
			await send('/update/download');
			loading = false;
			if (job || (alone && !unused())) {
				said = `Version ${latest} is downloaded. Press Update to start using it.`;
				return note(said);
			}
			tell(`Starting version ${latest}...`);
			note(`Starting version ${latest}...`);
			$('plan').disabled = true;
			await send('/update/install');
			console.info(`[Production Calculator ${VERSION}] Handing over to version ${latest}`);
			await swap(latest);
		} catch (error) {
			console.warn(`[Production Calculator ${VERSION}] ${error.message}`);
			news = await fetch(`${SERVER}/update/status`).then((reply) => reply.json()).catch(() => news);
			fail(error);
		} finally {
			loading = updating = false;
			$('update').disabled = $('install').disabled = $('check').disabled = $('plan').disabled = false;
			tell(said);
		}
	}

	async function send(path) {
		const reply = await fetch(SERVER + path, { method: 'POST' });
		if (!reply.ok) throw new Error((await reply.json()).error);
	}

	// CODE_INTERACT: Waits for the new version to answer, then loads its panel in place of this one; the game keeps running.
	async function swap(version) {
		for (const until = Date.now() + 120000; Date.now() < until;) {
			await new Promise((resolve) => setTimeout(resolve, 500));
			const now = await fetch(`${SERVER}/update`).then((reply) => reply.json()).catch(() => null);
			if (now?.failed) throw new Error(`Version ${version} didn't start, so you still have version ${now.version}.`);
			if (now?.version !== version) continue;
			return new Promise((resolve, reject) => {
				const script = make('script', { src: `/mods/production-calculator.js?v=${version}-${Date.now()}`, onload: resolve });
				script.onerror = () => reject(new Error('The new version is installed. It opens the next time the game starts.'));
				document.head.append(script);
			});
		}
		throw new Error('The update took too long. Quit the game and press Play again.');
	}

	const shown = () => host.classList.contains('shown');
	function toggle(open = !shown()) {
		host.classList.toggle('shown', open);
		if (open && !choices) load().catch(fail);
		if (open && choices) $('plan').focus();
		if (!open) {
			root.activeElement?.blur();
			window.focus();
		}
	}

	$('open').onclick = () => toggle(true);
	$('close').onclick = () => toggle(false);
	$('update').onclick = $('install').onclick = () => update();
	$('check').onclick = () => lookForUpdate(true);
	$('releases').onclick = () => window.open(news?.page ?? 'https://github.com/Trudedsec/production-calculator/releases');
	$('badge').onclick = () => {
		if (!$('settings').classList.contains('shown')) $('gear').click();
		$('updates').scrollIntoView({ block: 'nearest' });
	};
	$('sync').onclick = () => load(true).catch(fail);
	$('gear').onclick = () => {
		const open = $('settings').classList.toggle('shown');
		$('gear').setAttribute('aria-expanded', open);
	};
	$('reset').onclick = () => {
		settings = { ...DEFAULTS, recent: settings.recent };
		keep();
		load().catch(fail);
	};
	$('ask').onsubmit = plan;
	$('ask').addEventListener('click', (event) => {
		const { times, for: box } = event.target.dataset;
		if (times) $(box).value = Math.round($(box).value * times * 1000) / 1000;
	});
	$('stop').onclick = () => {
		if (!job) return;
		fetch(`${SERVER}/stop?job=${job.id}`).catch(() => {});
		job.stop.abort();
		finish();
		note('Stopped.');
	};
	$('look').onclick = (event) => {
		const kind = event.target.closest('[data-look]')?.dataset.look;
		if (!kind) return;
		look(kind);
		keep();
	};
	// CODE_INTERACT: Opens the full plan when a product is clicked on the Item Uses page.
	addEventListener('message', (event) => {
		if (job || !Object.values(frames).some((frame) => event.source === frame.contentWindow) || event.data?.calculator !== 'plan') return;
		look('want');
		product.value = event.data.product;
		$('rate').value = Math.round(event.data.rate * 1000) / 1000;
		plan();
	}, { signal: life.signal });
	$('settings').addEventListener('change', change);
	$('settings').onsubmit = (event) => event.preventDefault();
	root.addEventListener('keydown', (event) => {
		if (event.key === 'Escape') toggle(false);
		if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'v' && !event.target.matches?.('input, select')) {
			event.preventDefault();
			look('analyze');
			plan();
		}
		event.stopPropagation();
	});
	addEventListener('keydown', (event) => {
		if (event.altKey && event.code === `Key${settings.hotkey}`) {
			event.preventDefault();
			toggle();
		}
	}, { capture: true, signal: life.signal });
	const watchTheme = new MutationObserver(dress);
	watchTheme.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });

	// CODE_INTERACT: Takes this panel out of the game, so a new version's panel can replace it.
	const leave = () => {
		life.abort();
		watchTheme.disconnect();
		clearInterval(looking);
		host.remove();
	};
	const looking = setInterval(() => lookForUpdate(), 3600000);

	const attach = () => {
		const reopen = before?.shown();
		before?.leave();
		window.productionCalculator = { leave, shown };
		document.body.append(host);
		dress();
		console.info(`[Production Calculator ${VERSION}] The panel is in the game. Alt+${settings.hotkey} opens it.`);
		lookForUpdate().then(() => reopen && toggle(true));
	};
	if (document.body) attach();
	else addEventListener('DOMContentLoaded', attach);
})();
