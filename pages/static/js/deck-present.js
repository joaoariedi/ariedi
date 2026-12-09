/* Presentation mode for the decks: one block of the page at a time, scaled to fill the screen.
 *
 * serve_deck adds this script, deck-present.css and the control bar to every deck. A deck is a
 * long page whose column holds the cover, the sections and, in some decks, title cards and a
 * collapsed deep dive. Each of those blocks is a slide.
 *
 * - Scale: the decks size everything in rem, so a slide is scaled by changing the root font size.
 *   The layout stays real (no transform, no zoom), so the decks' own scripts keep measuring true
 *   pixels; they are told to redraw with a resize event. Every slide takes the screen's full
 *   width (the owner's choice: width before fit). One shorter than the screen is centred in it;
 *   one taller scrolls, and so does a slide whose drill-down is opened. The cover is the one
 *   exception: it always fits one screen (see fitCover).
 * - Keys: Right, J, N go on; Left, K go back; Space, Page Down and Down scroll a long slide first
 *   and go on at its end (Shift+Space, Page Up, Up the other way); Home and End; F is full
 *   screen; Escape leaves. P starts presenting. A swipe left or right turns the slide.
 * - A link to another part of the deck opens the slide that holds it.
 * - The bar repeats the deck's own languages, and its light and dark themes when it has them.
 * - ?present in the address opens the deck presenting (no full screen: that needs a gesture).
 */
(function () {
	'use strict';

	var MAX_SCALE = 3;                      // the scale stops here on very wide screens
	var COVER_FLOOR = 0.75;                 // a cover shrinks at most to this scale to fit one screen
	var NARROW = 720;                       // px: below this nothing shrinks, phone text is small already
	var SIDE = 0.04;                        // share of the width kept clear on each side (the 4vw there)
	var IDLE_MS = 2500;                     // a still pointer hides, with the bar, after this long
	var SWIPE = 50;                         // px a touch must travel sideways to turn the slide
	var STEP_KEYS = {
		ArrowRight: 'next', j: 'next', n: 'next', ArrowLeft: 'prev', k: 'prev',
		Home: 'first', End: 'last', Escape: 'exit', f: 'full', F: 'full'
	};
	var SCROLL_KEYS = { PageDown: 1, ArrowDown: 1, PageUp: -1, ArrowUp: -1 };   // scroll first, then turn

	var root = document.documentElement;
	var main = document.querySelector('main');
	var bar = document.getElementById('deck-present-bar');
	if (!main || !bar) return;

	var entry = document.getElementById('deck-present-entry');
	var entryButton = entry ? entry.querySelector('button') : null;
	var count = document.getElementById('deck-present-count');
	var status = document.getElementById('deck-present-status');
	var progress = document.getElementById('deck-present-progress');
	var languages = document.getElementById('deck-present-langs');
	var buttons = {};
	Array.prototype.forEach.call(bar.querySelectorAll('button[data-act]'), function (button) {
		buttons[button.getAttribute('data-act')] = button;
	});

	var presenting = false, slides = [], current = 0;
	var baseFont = 16, fontBefore = '';
	var selfResize = false, refitQueued = false, staysAfterFullscreen = false;
	var idleTimer = 0, touch = null, languagePairs = [], focusBefore = null, themeButtons = [];

	// The slides: every block of the deck's column that is on the page. A block inside a closed
	// <details> is not, and the footer is the page's, not a slide.
	function findSlides() {
		var column = main.querySelector('.col') || main;
		return Array.prototype.filter.call(column.children, function (el) {
			return !/^(FOOTER|SCRIPT|STYLE|LINK|TEMPLATE)$/.test(el.tagName) && el.getClientRects().length > 0;
		});
	}

	function slideOf(el) {
		for (var i = 0; el && i < slides.length; i++) {
			if (slides[i] === el || slides[i].contains(el)) return i;
		}
		return -1;
	}

	// The slide the reader is on: the last one whose top is above the upper third of the screen.
	function slideInView() {
		var line = window.innerHeight * 0.3, index = 0;
		slides.forEach(function (el, i) {
			if (el.getBoundingClientRect().top <= line) index = i;
		});
		return index;
	}

	function hashTarget(hash) {
		try {
			return hash.length > 1 ? document.getElementById(decodeURIComponent(hash.slice(1))) : null;
		} catch (e) {
			return null;   // a malformed escape in the address
		}
	}

	function setScale(scale) {
		root.style.fontSize = (baseFont * scale) + 'px';
	}

	// The decks redraw their charts and wires on resize; a new scale is a resize to them.
	function announceResize() {
		selfResize = true;
		window.dispatchEvent(new Event('resize'));
		selfResize = false;
	}

	// The largest scale from `from` down to `floor` at which the column is no taller than roomH,
	// left applied; 0 when none is. Each try shrinks by what the height asks for; the bisection
	// then takes back what a reflowing column made it overshoot.
	function shrinkToFit(box, roomH, from, floor) {
		var tooBig = from, scale = from;
		for (var i = 0; i < 6 && box.offsetHeight > roomH; i++) {
			tooBig = scale;
			scale *= Math.max(0.7, roomH / box.offsetHeight) * 0.99;
			if (scale < floor) return 0;
			setScale(scale);
		}
		if (box.offsetHeight > roomH) return 0;
		for (var j = 0; j < 4 && tooBig > scale; j++) {
			var middle = (scale + tooBig) / 2;
			setScale(middle);
			if (box.offsetHeight <= roomH) scale = middle; else tooBig = middle;
		}
		setScale(scale);
		return scale;
	}

	// A cover is one screen, never a scroll. First with its column opened to the screen's width
	// (present-cover), so it stays as wide as the other slides and only its type gets smaller. A
	// cover whose picture grows with the width cannot fit that way: it is scaled down whole. If
	// neither fits (a phone held sideways), it stays at full width and scrolls like any slide.
	function fitCover(box, widest) {
		var stage = window.getComputedStyle(main);              // the room above and below is main's padding
		var roomH = window.innerHeight - parseFloat(stage.paddingTop) - parseFloat(stage.paddingBottom);
		var floor = window.innerWidth < NARROW ? widest : COVER_FLOOR;
		if (box.offsetHeight <= roomH) return;
		root.classList.add('present-cover');
		if (shrinkToFit(box, roomH, widest, floor)) return;
		root.classList.remove('present-cover');
		setScale(widest);
		if (!shrinkToFit(box, roomH, widest, floor)) setScale(widest);
	}

	function fit() {
		var slide = slides[current];
		root.classList.remove('present-cover');
		setScale(1);                                            // measure the column at the deck's own size
		var widest = Math.min(MAX_SCALE, window.innerWidth * (1 - 2 * SIDE) / slide.offsetWidth);
		setScale(widest);
		if (slide.tagName === 'HEADER') fitCover(slide.parentNode, widest);
		announceResize();
	}

	function show(index, back) {
		slides.forEach(function (el, i) {
			el.classList.remove('present-in', 'present-back');
			el.classList.toggle('present-slide', i === index);
			if (i === index) el.removeAttribute('data-present-off');
			else el.setAttribute('data-present-off', '');
		});
		var slide = slides[index];
		void slide.offsetWidth;                                 // restarts the entrance animation
		slide.classList.add('present-in');
		slide.classList.toggle('present-back', back);
	}

	function report() {
		var n = current + 1, total = slides.length, id = slides[current].id;
		count.textContent = n + ' / ' + total;
		status.textContent = bar.getAttribute('data-status').replace('{n}', n).replace('{total}', total);
		progress.style.transform = 'scaleX(' + (n / total) + ')';
		buttons.prev.setAttribute('aria-disabled', String(current === 0));
		buttons.next.setAttribute('aria-disabled', String(current === total - 1));
		// a slide without an id clears the hash, so a reload does not open the one before it
		var place = id ? '#' + id : window.location.pathname + window.location.search;
		if (window.history.replaceState) window.history.replaceState(null, '', place);
	}

	function go(index) {
		index = Math.max(0, Math.min(slides.length - 1, index));
		if (index === current) return;
		var back = index < current;
		current = index;
		show(current, back);
		fit();
		window.scrollTo({ top: 0, left: 0, behavior: 'instant' });
		report();
	}

	function wake() {
		root.classList.remove('present-idle');
		window.clearTimeout(idleTimer);
		if (!presenting) return;
		idleTimer = window.setTimeout(function () { root.classList.add('present-idle'); }, IDLE_MS);
	}

	function requestFullscreen() {
		if (!root.requestFullscreen) return;
		var asked = root.requestFullscreen();
		if (asked && asked.catch) asked.catch(function () {});   // refused: present in the window
	}

	// byKeyboard: the Present button was pressed with Enter or Space, so focus goes to the bar
	// (the button itself is about to hide). P and a mouse click leave focus alone: the next Space
	// must scroll or turn the slide, not press a button.
	function enter(fullscreen, atHash, byKeyboard) {
		if (presenting) return;
		slides = findSlides();
		if (!slides.length) return;
		var start = atHash ? slideOf(hashTarget(window.location.hash)) : -1;
		if (start < 0) start = slideInView();
		Array.prototype.forEach.call(slides[0].parentNode.children, function (el) {
			if (slides.indexOf(el) < 0) el.setAttribute('data-present-off', '');   // the footer and the like
		});
		presenting = true;
		focusBefore = document.activeElement;
		fontBefore = root.style.fontSize;
		baseFont = parseFloat(window.getComputedStyle(root).fontSize) || 16;
		root.classList.add('presenting');
		bar.hidden = false;
		current = -1;
		go(start);
		syncLanguages();
		syncTheme();
		wake();
		if (byKeyboard) buttons.next.focus({ preventScroll: true });
		// said again a frame after the bar appears, or screen readers miss the first "Slide 1 of N"
		status.textContent = '';
		window.requestAnimationFrame(function () { if (presenting) report(); });
		if (fullscreen) requestFullscreen();
	}

	// ?present opened the deck presenting; once left, a reload should not start it again.
	function dropPresentParam() {
		if (!window.history.replaceState || !/[?&]present(=|&|$)/.test(window.location.search)) return;
		var params = new URLSearchParams(window.location.search);
		params.delete('present');
		var query = params.toString();
		window.history.replaceState(null, '', window.location.pathname + (query ? '?' + query : '') + window.location.hash);
	}

	function exit() {
		if (!presenting) return;
		var slide = slides[current];
		presenting = false;
		wake();
		root.classList.remove('presenting', 'present-cover');
		root.style.fontSize = fontBefore;
		bar.hidden = true;
		Array.prototype.forEach.call(document.querySelectorAll('[data-present-off]'), function (el) {
			el.removeAttribute('data-present-off');
		});
		slide.classList.remove('present-slide', 'present-in', 'present-back');
		if (document.fullscreenElement && document.exitFullscreen) document.exitFullscreen();
		dropPresentParam();
		announceResize();
		slide.scrollIntoView({ block: 'start', behavior: 'instant' });   // back on the page, at the same place
		// focus returns to where it was (the Present button, when that started it), never to a new place
		if (focusBefore && focusBefore !== document.body && focusBefore.getClientRects().length) {
			focusBefore.focus({ preventScroll: true });
		}
		focusBefore = null;
	}

	function toggleFullscreen() {
		if (!document.fullscreenElement) return requestFullscreen();
		staysAfterFullscreen = true;                             // F leaves full screen, not the presentation
		var left = document.exitFullscreen();
		if (left && left.catch) left.catch(function () {});
	}

	// A deck with two themes has its own switch (two buttons that call setTheme) in the index,
	// which is out of sight while presenting. The bar's button presses whichever one is not on.
	function switchTheme() {
		var other = themeButtons.filter(function (button) { return button.getAttribute('aria-pressed') !== 'true'; })[0];
		if (!other) return;
		other.click();
		syncTheme();
		if (presenting) fit();
	}

	// The bar's button reads "Light theme", pressed or not: pressed while the deck's light one is.
	function syncTheme() {
		var light = themeButtons.filter(function (button) { return /light/.test(button.getAttribute('onclick')); })[0];
		if (light) buttons.theme.setAttribute('aria-pressed', light.getAttribute('aria-pressed') || 'false');
	}

	var ACTIONS = {
		theme: switchTheme,
		next: function () { go(current + 1); },
		prev: function () { go(current - 1); },
		first: function () { go(0); },
		last: function () { go(slides.length - 1); },
		full: toggleFullscreen,
		exit: exit
	};

	function canScroll(down) {
		var top = window.pageYOffset || 0;
		return down ? top + window.innerHeight < root.scrollHeight - 2 : top > 2;
	}

	// What a key does while presenting; null leaves it to the browser (it scrolls a long slide).
	function actionFor(e) {
		if (Object.prototype.hasOwnProperty.call(STEP_KEYS, e.key)) return STEP_KEYS[e.key];
		var direction = e.key === ' ' ? (e.shiftKey ? -1 : 1) : SCROLL_KEYS[e.key];
		if (!direction || canScroll(direction > 0)) return null;
		return direction > 0 ? 'next' : 'prev';
	}

	// Not ours: a key something else already handled, a shortcut with a modifier, typing in a field.
	function notOurKey(e) {
		var field = e.target.closest && e.target.closest('input, textarea, select, [contenteditable]');
		return e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey || !!field;
	}

	// Space and Enter belong to the control that has focus: a button, a drill-down, a link.
	function controlsOwnKey(e) {
		var control = e.target.closest && e.target.closest('button, summary, a');
		return (e.key === ' ' || e.key === 'Enter') && !!control;
	}

	function onKey(e) {
		if (notOurKey(e)) return;
		if (!presenting) {
			if (e.key !== 'p' && e.key !== 'P') return;
			e.preventDefault();
			return enter(true, false, false);
		}
		wake();
		var action = controlsOwnKey(e) ? null : actionFor(e);
		if (!action) return;
		e.preventDefault();
		e.stopPropagation();                                     // the decks' own j / k section jumps stay out
		ACTIONS[action]();
	}

	// A link to another part of the deck opens the slide that holds it.
	function onClick(e) {
		// like the bar's buttons: a drill-down opened with the mouse gives Space back to the slide
		var summary = presenting && e.detail && e.target.closest ? e.target.closest('summary') : null;
		if (summary) summary.blur();
		var link = presenting && e.target.closest ? e.target.closest('a[href^="#"]') : null;
		var target = link ? hashTarget(link.getAttribute('href')) : null;
		var index = slideOf(target);
		if (index < 0) return;
		e.preventDefault();
		go(index);
		if (target !== slides[index]) target.scrollIntoView({ block: 'center', behavior: 'instant' });
	}

	// A wide table or diagram that scrolls sideways keeps its swipe.
	function scrollsSideways(el) {
		for (; el && el !== main; el = el.parentElement) {
			if (el.scrollWidth > el.clientWidth + 1 && /auto|scroll/.test(window.getComputedStyle(el).overflowX)) return true;
		}
		return false;
	}

	function onTouchStart(e) {
		touch = null;
		if (!presenting) return;
		wake();
		if (e.touches.length !== 1 || scrollsSideways(e.target)) return;
		touch = { x: e.touches[0].clientX, y: e.touches[0].clientY };
	}

	function onTouchEnd(e) {
		if (!presenting || !touch) return;
		var dx = e.changedTouches[0].clientX - touch.x, dy = e.changedTouches[0].clientY - touch.y;
		touch = null;
		if (Math.abs(dx) < SWIPE || Math.abs(dx) < 2 * Math.abs(dy)) return;
		go(current + (dx < 0 ? 1 : -1));
	}

	function refitSoon() {
		if (!presenting || selfResize || refitQueued) return;
		refitQueued = true;
		window.requestAnimationFrame(function () {
			refitQueued = false;
			if (presenting) fit();
		});
	}

	function onFullscreenChange() {
		var on = !!document.fullscreenElement;
		buttons.full.setAttribute('aria-pressed', String(on));
		if (!on && presenting && !staysAfterFullscreen) exit();   // Escape left full screen: leave with it
		staysAfterFullscreen = false;
	}

	// The bar offers the deck's own languages: each button presses the deck's, so the deck stays
	// the one that switches, and the slide is fitted again to the new text.
	function buildLanguages() {
		var deckButtons = document.querySelectorAll('nav.side button[onclick*="setLang"]');
		if (deckButtons.length < 2) return;
		Array.prototype.forEach.call(deckButtons, function (deckButton) {
			var button = document.createElement('button');
			button.type = 'button';
			button.textContent = deckButton.textContent.trim();
			var code = /setLang\('([\w-]+)'\)/.exec(deckButton.getAttribute('onclick'));
			if (code) button.lang = code[1];                     // "PT-BR" is read as Portuguese
			button.addEventListener('click', function () {
				deckButton.click();
				syncLanguages();
				if (presenting) fit();
			});
			languages.appendChild(button);
			languagePairs.push([button, deckButton]);
		});
	}

	function syncLanguages() {
		languagePairs.forEach(function (pair) {
			pair[0].setAttribute('aria-pressed', pair[1].getAttribute('aria-pressed') || 'false');
		});
	}

	function onBarClick(e) {
		var button = e.target.closest('button');
		if (!button) return;
		// A mouse click leaves focus on the button: the next Space would press it again instead of
		// scrolling the slide, and the bar would never hide. Keyboard presses (detail 0) keep focus.
		if (e.detail) button.blur();
		var action = button.getAttribute('data-act');
		if (action && button.getAttribute('aria-disabled') !== 'true') ACTIONS[action]();
	}

	function init() {
		buildLanguages();
		themeButtons = Array.prototype.slice.call(document.querySelectorAll('nav.side button[onclick*="setTheme"]'));
		buttons.theme.hidden = themeButtons.length !== 2;
		if (!document.fullscreenEnabled) buttons.full.hidden = true;
		bar.addEventListener('click', onBarClick);
		document.addEventListener('keydown', onKey, true);
		document.addEventListener('click', onClick);
		document.addEventListener('fullscreenchange', onFullscreenChange);
		document.addEventListener('pointermove', wake, { passive: true });
		document.addEventListener('touchstart', onTouchStart, { passive: true });
		document.addEventListener('touchend', onTouchEnd, { passive: true });
		window.addEventListener('resize', refitSoon);
		if (document.fonts && document.fonts.ready) document.fonts.ready.then(refitSoon);
		if (entryButton) {
			entryButton.addEventListener('click', function (e) { enter(true, false, e.detail === 0); });
			entry.hidden = false;
		}
		if (/[?&]present(=|&|$)/.test(window.location.search)) enter(false, true, false);
	}

	if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
	else init();
})();
