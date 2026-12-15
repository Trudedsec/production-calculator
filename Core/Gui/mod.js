// INFO: Adds a Calculator button to Incremental Factory that asks the Production Calculator for 3 plans and shows them.
(() => {
	const SERVER = `http://127.0.0.1:${/*PORT*/8765}`;
	const MODE = new URL(location.href).searchParams.get('mode') === 'micro' ? 'Infinite' : 'Factory Empire';

	const host = document.createElement('div');
	host.id = 'production-calculator';
	const root = host.attachShadow({ mode: 'open' });
	root.innerHTML = `
<style>
	:host { all: initial; font: 13px system-ui, sans-serif; color: #e8e8e8; }
	button, select, input { font: inherit; color: inherit; background: #2a2a2a; border: 1px solid #555; border-radius: 4px; padding: 4px 8px; }
	button { cursor: pointer; }
	button:hover { border-color: #aaa; }
	#open { position: fixed; right: 12px; bottom: 12px; z-index: 2147483000; background: #1d1d1d; }
	#panel { position: fixed; inset: 4vh 4vw; z-index: 2147483001; display: none; flex-direction: column;
		background: #171717; border: 1px solid #555; border-radius: 8px; box-shadow: 0 8px 40px #000a; }
	#panel.shown { display: flex; }
	form { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; padding: 10px; border-bottom: 1px solid #333; }
	#rate { width: 80px; }
	#switches { display: flex; flex-wrap: wrap; gap: 8px; }
	#switches label { display: flex; gap: 3px; align-items: center; }
	#close { margin-left: auto; }
	#note { padding: 6px 10px; min-height: 18px; color: #bbb; }
	#note.bad { color: #ff8a7a; }
	iframe { flex: 1; width: 100%; border: 0; border-radius: 0 0 8px 8px; background: #fff; }
</style>
<button id="open" title="Production Calculator">Calculator</button>
<div id="panel">
	<form>
		<select id="mode"></select>
		<select id="product"></select>
		<input id="rate" type="number" min="0" step="any" value="200" title="Per tick">
		<select id="power" title="Power"></select>
		<span id="switches" title="Ticked is used"></span>
		<button id="plan" type="submit">Plan</button>
		<button id="close" type="button">Close</button>
	</form>
	<div id="note"></div>
	<iframe title="Plans"></iframe>
</div>`;

	const $ = (id) => root.getElementById(id);
	const note = (text, bad = false) => {
		$('note').textContent = text;
		$('note').className = bad ? 'bad' : '';
	};
	const options = (select, values, chosen) => {
		select.replaceChildren(...values.map(({ id, name }) => new Option(name, id, false, id === chosen)));
	};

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

	async function load(mode) {
		note('Loading...');
		const choices = await (await ask(`/choices?mode=${encodeURIComponent(mode)}`)).json();
		options($('mode'), choices.modes.map((name) => ({ id: name, name })), choices.mode);
		options($('product'), choices.products, $('product').value || 'drone');
		options($('power'), choices.power.map((name) => ({ id: name, name })), choices.power[0]);
		$('switches').replaceChildren(...choices.switches.map((name) => {
			const label = document.createElement('label');
			label.innerHTML = `<input type="checkbox" checked value="${name}">${name.replaceAll('_', ' ')}`;
			return label;
		}));
		note('');
	}

	async function plan(event) {
		event.preventDefault();
		const off = [...$('switches').querySelectorAll('input:not(:checked)')].map((box) => box.value);
		const query = new URLSearchParams({
			mode: $('mode').value, product: $('product').value, rate: $('rate').value,
			power: $('power').value, off: off.join(','),
		});
		$('plan').disabled = true;
		note('Planning and simulating 3 factories. A big one can take a minute...');
		try {
			$('panel').querySelector('iframe').srcdoc = await (await ask(`/plan?${query}`)).text();
			note('');
		} catch (error) {
			note(error.message, true);
		} finally {
			$('plan').disabled = false;
		}
	}

	$('open').onclick = () => {
		$('panel').classList.add('shown');
		if (!$('mode').options.length) load(MODE).catch((error) => note(error.message, true));
	};
	$('close').onclick = () => $('panel').classList.remove('shown');
	$('mode').onchange = () => load($('mode').value).catch((error) => note(error.message, true));
	root.querySelector('form').onsubmit = plan;
	root.addEventListener('keydown', (event) => event.stopPropagation());

	const attach = () => document.body.append(host);
	if (document.body) attach();
	else addEventListener('DOMContentLoaded', attach);
})();
