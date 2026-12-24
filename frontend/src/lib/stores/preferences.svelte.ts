import type { SettingsData, SunMode, Theme } from '#lib/api/types';
import { applyCircadian } from '#lib/styles/circadian';

interface PreferencesState {
	theme: Theme;
	compactView: boolean;
	sunMode: SunMode;
	initialized: boolean;
}

export const prefsState = $state<PreferencesState>({
	theme: 'aether',
	compactView: false,
	sunMode: 'auto',
	initialized: false
});

const themes: Theme[] = ['aether', 'terrace', 'mist'];
const sunModes: SunMode[] = ['auto', 'dawn', 'day', 'golden', 'night'];
let clock: ReturnType<typeof setInterval> | undefined;

interface CircadianEngine {
	setTheme(theme: Theme): void;
	setMode(mode: SunMode): void;
}

function storedValue(key: string): string | null {
	try {
		return localStorage.getItem(key);
	} catch {
		return null;
	}
}

function storeValue(key: string, value: string): void {
	try {
		localStorage.setItem(key, value);
	} catch {
		// Browser storage may be disabled; the in-memory preference still applies.
	}
}

function apply(): void {
	if (typeof document === 'undefined') return;
	if (prefsState.compactView) {
		document.documentElement.setAttribute('data-density', 'compact');
	} else {
		document.documentElement.removeAttribute('data-density');
	}
	const engine = (window as Window & { Circadian?: CircadianEngine }).Circadian;
	if (engine) {
		engine.setTheme(prefsState.theme);
		engine.setMode(prefsState.sunMode);
	} else {
		applyCircadian(prefsState.theme, prefsState.sunMode);
	}
}

function startClock(): void {
	if (clock || typeof window === 'undefined') return;
	clock = setInterval(() => {
		if (prefsState.sunMode === 'auto') apply();
	}, 60_000);
	document.addEventListener('visibilitychange', () => {
		if (!document.hidden && prefsState.sunMode === 'auto') apply();
	});
}

export function initializePreferences(settings: Pick<SettingsData, 'theme' | 'compact_view'>): void {
	prefsState.theme = themes.includes(settings.theme) ? settings.theme : 'aether';
	prefsState.compactView = settings.compact_view;
	const savedMode = storedValue('dg-sun-mode');
	prefsState.sunMode = sunModes.includes(savedMode as SunMode) ? (savedMode as SunMode) : 'auto';
	prefsState.initialized = true;
	storeValue('dg-solarpunk-theme', prefsState.theme);
	apply();
	startClock();
}

export function initializePublicPreferences(): void {
	const savedTheme = storedValue('dg-solarpunk-theme');
	const savedMode = storedValue('dg-sun-mode');
	prefsState.theme = themes.includes(savedTheme as Theme) ? (savedTheme as Theme) : 'aether';
	prefsState.compactView = false;
	prefsState.sunMode = sunModes.includes(savedMode as SunMode) ? (savedMode as SunMode) : 'auto';
	prefsState.initialized = true;
	apply();
	startClock();
}

export function setThemeLocal(theme: Theme): void {
	prefsState.theme = theme;
	storeValue('dg-solarpunk-theme', theme);
	apply();
}

export function setSunMode(mode: SunMode): void {
	prefsState.sunMode = mode;
	storeValue('dg-sun-mode', mode);
	apply();
}

export function setCompactView(value: boolean): void {
	prefsState.compactView = value;
	apply();
}
