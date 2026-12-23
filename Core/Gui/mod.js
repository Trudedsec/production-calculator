// INFO: The Calculator panel inside Incremental Factory; it reads the current save and matches the game's theme.
(() => {
	const SERVER = `http://127.0.0.1:${/*PORT*/8765}`;
	const STORE = 'production-calculator';
	const DEFAULTS = {
		sync: true, mode: 'game', base: 'macro', tiers: {}, rate: 200, power: 'coal', headroom: 5,
		off: [], hotkey: 'C', corner: 'right', button: true, theme: 'game', product: 'drone',
		look: 'want', item: 'quartz', have: 256,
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

	const POWER_NAMES = { coal: 'Coal', solar: 'Solar', nuclear: 'Nuclear', own: 'Already built' };

	let settings = { ...DEFAULTS, ...JSON.parse(localStorage.getItem(STORE) || '{}') };
	let save = null;
	let choices = null;
	const keep = () => localStorage.setItem(STORE, JSON.stringify(settings));

	const host = document.createElement('div');
	host.id = 'production-calculator';
	const root = host.attachShadow({ mode: 'open' });
	root.innerHTML = `
<style>
	:host { all: initial; --accent: #e0a860; --ground: #171717; --raised: #222; --line: #333; --ink: #e8e8e8; --soft: #a3a3a3;
		font: 13px "Segoe UI", system-ui, sans-serif; color: var(--ink); }
	* { box-sizing: border-box; }
	button, select, input { font: inherit; color: inherit; background: var(--raised); border: 1px solid var(--line); border-radius: 4px; padding: 4px 8px; }
	button { cursor: pointer; transition: border-color .15s, background .15s; }
	button:hover, select:hover, input:hover { border-color: var(--accent); }
	:focus-visible { outline: 2px solid var(--accent); outline-offset: 1px; }
	.primary { background: var(--accent); border-color: var(--accent); color: #171717; font-weight: 600; }
	#open { position: fixed; bottom: 12px; right: 12px; z-index: 2147483000; background: var(--ground); border-color: var(--accent);
		transition: opacity .2s, transform .2s; }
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
	.pick li[aria-disabled=true] { opacity: .55; cursor: not-allowed; }
	.pick li small { margin-left: auto; color: var(--soft); text-align: right; }
	#note { padding: 6px 10px; min-height: 30px; color: var(--soft); }
	#note.bad { color: #ff8a7a; }
	.body { position: relative; flex: 1; display: flex; min-height: 0; }
	iframe { flex: 1; width: 100%; border: 0; opacity: 0; transition: opacity .25s; }
	iframe.ready { opacity: 1; }
	#settings { display: block; position: absolute; inset: 0 0 0 auto; width: min(360px, 100%); overflow: auto; padding: 12px 14px;
		background: var(--raised); border-left: 1px solid var(--line); transform: translateX(100%); transition: transform .2s ease; }
	#settings.shown { transform: none; }
	fieldset { border: 1px solid var(--line); border-radius: 6px; margin: 0 0 12px; padding: 8px 10px; display: grid; gap: 6px; }
	legend { color: var(--soft); padding: 0 4px; }
	label { display: flex; gap: 6px; align-items: center; justify-content: space-between; }
	label.box { justify-content: flex-start; }
	label input[type=number] { width: 80px; }
	#custom[hidden] { display: none; }
	@media (prefers-reduced-motion: reduce) { *, #panel, :host(.shown) #panel { transition: none !important; } }
</style>
<button id="open" title="Production Calculator">Calculator</button>
<div id="panel" role="dialog" aria-label="Production Calculator">
	<header>
		<h2>Production Calculator</h2>
		<span id="where"></span>
		<span class="end">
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
		<span data-in="have both"><input id="have" type="number" min="0" step="any" aria-label="Supply per tick"></span><span class="unit" data-in="have both">/t</span>
		<label data-in="want both">Product <span class="pick" id="product"></span></label>
		<span data-in="want both"><input id="rate" type="number" min="0" step="any" aria-label="Production per tick"></span><span class="unit" data-in="want both">/t</span>
		<label data-in="want">Power <select id="power"></select></label>
		<span data-in="analyze" id="copied">Select parcels in the game, Ctrl+C, then Ctrl+V here</span>
		<button id="plan" class="primary" type="submit">Plan</button>
	</form>
	<div id="note"></div>
	<div class="body">
		<iframe title="Plans"></iframe>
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

	// INFO: An item picker you can type in: it lists items by group, finds them by any part of the name, and shows what research a locked one needs.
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
				row.setAttribute('aria-disabled', Boolean(item.needs));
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
			mark(words.length ? Math.max(0, found.findIndex((item) => !item.needs)) : Math.max(0, found.indexOf(chosen)));
		};
		const take = (option) => {
			const item = items.find((one) => one.id === option?.dataset.id);
			if (!item || item.needs) return;
			show(item);
			close();
		};
		input.onfocus = () => input.select();
		input.onclick = () => list.hidden && open();
		input.oninput = () => open(input.value);
		input.onblur = () => {
			const typed = input.value.trim().toLowerCase();
			show(items.find((item) => !item.needs && item.name.toLowerCase() === typed) ?? chosen);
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
				show(ready.find((item) => item.id === wanted) ?? ready[0]);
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
		const page = $('panel').querySelector('iframe').contentDocument?.documentElement;
		page?.setAttribute('data-theme', theme);
		for (const [name, value] of Object.entries(colours)) {
			host.style.setProperty(`--${name}`, value);
			page?.style.setProperty(`--${name}`, value);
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

	async function ask(path) {
		let reply;
		try {
			reply = await fetch(SERVER + path);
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

		field('mode').replaceChildren(new Option(`Follow the game (${gameMode()})`, 'game'),
			...choices.modes.map((one) => new Option(one.name, one.id)));
		for (const name of ['sync', 'button']) field(name).checked = settings[name];
		field('sync').disabled = mode() === 'custom';
		for (const name of ['mode', 'theme', 'base', 'rate', 'headroom', 'hotkey', 'corner']) field(name).value = settings[name];
		$('custom').hidden = mode() !== 'custom';
		$('tiers').replaceChildren(...Object.entries(choices.tiers).filter(([, top]) => top > 0).map(([name, top]) => {
			const label = document.createElement('label');
			label.textContent = name.replaceAll('_', ' ');
			const dial = Object.assign(document.createElement('input'), { type: 'number', min: 0, max: top, step: 1, name: `tier:${name}` });
			dial.value = Math.min(settings.tiers[name] ?? top, top);
			label.append(dial);
			return label;
		}));
		$('switches').replaceChildren(...choices.switches.map((name) => {
			const label = document.createElement('label');
			label.className = 'box';
			const box = Object.assign(document.createElement('input'), { type: 'checkbox', name: `use:${name}`, checked: !settings.off.includes(name) });
			label.append(box, name.replaceAll('_', ' '));
			return label;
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
		note(settings.sync && !save && mode() !== 'custom' ? 'No save found yet, so every research counts.' : '');
	}

	// INFO: Switches the form between the planner, the supply check, item uses and the analyzer.
	function look(kind) {
		settings.look = kind;
		for (const tab of $('look').children) tab.setAttribute('aria-selected', tab.dataset.look === kind);
		$('ask').dataset.look = kind;
		$('plan').textContent = { want: 'Plan', have: 'Show uses', both: 'Check supply', analyze: 'Analyze copy' }[kind];
	}

	async function plan(event) {
		event?.preventDefault();
		Object.assign(settings, { product: product.value, power: $('power').value, item: supplied.value, have: Number($('have').value) });
		keep();
		$('plan').disabled = true;
		const asking = {
			want: () => `/plan?${query({ product: settings.product, rate: $('rate').value, power: settings.power })}`,
			have: () => `/reach?${query({ item: settings.item, have: $('have').value })}`,
			both: () => `/reach?${query({ item: settings.item, have: $('have').value, product: settings.product, rate: $('rate').value })}`,
		}[settings.look];
		note(settings.look === 'want' ? 'Planning and simulating 4 factories. Big ones can take a minute...' : 'Working it out...');
		try {
			const page = settings.look === 'analyze' ? await analyze() : await (await ask(asking())).text();
			const frame = $('panel').querySelector('iframe');
			frame.classList.remove('ready');
			frame.onload = () => {
				dress();
				frame.classList.add('ready');
			};
			frame.srcdoc = page;
			note('');
		} catch (error) {
			fail(error);
		} finally {
			$('plan').disabled = false;
		}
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
			$('copied').textContent = `${copied.length} parcel${copied.length === 1 ? '' : 's'} copied: Ctrl+V here to analyze`;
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
	addEventListener('keydown', watchCopy, true);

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
	}

	const shown = () => host.classList.contains('shown');
	function toggle(open = !shown()) {
		host.classList.toggle('shown', open);
		if (open && !choices) load().catch(fail);
		if (open && choices) $('plan').focus();
	}

	$('open').onclick = () => toggle(true);
	$('close').onclick = () => toggle(false);
	$('sync').onclick = () => load(true).catch(fail);
	$('gear').onclick = () => {
		const open = $('settings').classList.toggle('shown');
		$('gear').setAttribute('aria-expanded', open);
	};
	$('reset').onclick = () => {
		settings = { ...DEFAULTS };
		keep();
		load().catch(fail);
	};
	$('ask').onsubmit = plan;
	$('look').onclick = (event) => {
		const kind = event.target.closest('[data-look]')?.dataset.look;
		if (!kind) return;
		look(kind);
		keep();
	};
	// CODE_INTERACT: Opens the full plan when a product is clicked on the Item Uses page.
	addEventListener('message', (event) => {
		if (event.source !== $('panel').querySelector('iframe').contentWindow || event.data?.calculator !== 'plan') return;
		look('want');
		product.value = event.data.product;
		$('rate').value = Math.round(event.data.rate * 1000) / 1000;
		plan();
	});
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
	}, true);
	new MutationObserver(dress).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });

	const attach = () => {
		document.body.append(host);
		dress();
	};
	if (document.body) attach();
	else addEventListener('DOMContentLoaded', attach);
})();
