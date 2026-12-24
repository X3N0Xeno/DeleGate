import type { SunMode, Theme } from '../api/types';

type Phase = 'dawn' | 'day' | 'golden' | 'night';
type Palette = Record<string, string>;

const keys = [
	'--bg-canvas',
	'--bg-surface',
	'--bg-elevated',
	'--border-hairline',
	'--text-primary',
	'--text-secondary',
	'--accent-primary',
	'--accent-solar',
	'--ambient-sky-glow'
] as const;

const palettes: Record<Theme, Record<Phase, readonly string[]>> = {
	aether: {
		dawn: ['#F4F8F4', '#FFFFFF', '#EAF2EB', '#CFE2D4', '#132E22', '#3C614F', '#059669', '#D97706', '#FDE68A'],
		day: ['#F8FAF8', '#FFFFFF', '#EDF4EF', '#D1E3D8', '#0D261C', '#355948', '#047857', '#D97706', '#FEF3C7'],
		golden: ['#FAF7EE', '#FFFDF7', '#F2ECD9', '#E3DAC1', '#262414', '#5A5237', '#047857', '#D97706', '#FCD34D'],
		night: ['#06140D', '#0C2016', '#132E20', '#1E4532', '#ECFDF5', '#A7F3D0', '#10B981', '#FBBF24', '#064E3B']
	},
	terrace: {
		dawn: ['#FBF3E8', '#FFFBF6', '#F3E5D4', '#E2CEBA', '#2E1810', '#6B4739', '#C2410C', '#B45309', '#FED7AA'],
		day: ['#FAF4ED', '#FFFDF9', '#F4E8DC', '#E3CFBE', '#26140B', '#614133', '#C2410C', '#B45309', '#FFEDD5'],
		golden: ['#F9EDE0', '#FFF9F2', '#F0DDCB', '#DEC2A8', '#2E1408', '#6E3E26', '#C2410C', '#EA580C', '#FDBA74'],
		night: ['#160E0B', '#231712', '#33211B', '#4D3229', '#FFF7ED', '#FDBA74', '#FB923C', '#F59E0B', '#7C2D12']
	},
	mist: {
		dawn: ['#EDF5FA', '#FAFCFE', '#E1EDF5', '#C8DDEB', '#0B202E', '#36566D', '#0284C7', '#6366F1', '#BAE6FD'],
		day: ['#F0F6FA', '#FFFFFF', '#E2EEF5', '#CBE0EC', '#081E2B', '#315166', '#0284C7', '#4F46E5', '#CFEAFC'],
		golden: ['#EDF3F7', '#FAFCFE', '#DFE9F0', '#C5D7E3', '#101E29', '#3D5466', '#0284C7', '#8B5CF6', '#DDD6FE'],
		night: ['#071018', '#0E1B26', '#152737', '#203A50', '#F0F9FF', '#BAE6FD', '#38BDF8', '#818CF8', '#0369A1']
	}
};

const stops: ReadonlyArray<readonly [number, Phase]> = [
	[0, 'night'],
	[5, 'night'],
	[6.5, 'dawn'],
	[8.5, 'day'],
	[16, 'day'],
	[18, 'golden'],
	[19.5, 'night'],
	[24, 'night']
];

const previewHour: Record<Exclude<SunMode, 'auto'>, number> = {
	dawn: 6.5,
	day: 12,
	golden: 18,
	night: 23
};

const phaseLabels: Record<Phase, string> = {
	dawn: 'Dawn',
	day: 'Solar day',
	golden: 'Golden hour',
	night: 'Bio-Night'
};

function parseHex(hex: string): [number, number, number] {
	const value = Number.parseInt(hex.slice(1), 16);
	return [(value >> 16) & 255, (value >> 8) & 255, value & 255];
}

function hex(rgb: number[]): string {
	return `#${rgb
		.map((value) => Math.round(Math.max(0, Math.min(255, value))).toString(16).padStart(2, '0'))
		.join('')}`;
}

function mix(a: string, b: string, amount: number): string {
	const left = parseHex(a);
	const right = parseHex(b);
	return hex(left.map((value, index) => value + (right[index] - value) * amount));
}

function luminance(color: string): number {
	return parseHex(color)
		.map((value) => {
			const channel = value / 255;
			return channel <= 0.03928 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
		})
		.reduce((sum, value, index) => sum + value * [0.2126, 0.7152, 0.0722][index], 0);
}

function contrast(a: string, b: string): number {
	const left = luminance(a);
	const right = luminance(b);
	return (Math.max(left, right) + 0.05) / (Math.min(left, right) + 0.05);
}

function ensureContrast(foreground: string, backgrounds: string[], minimum: number): string {
	const worst = (candidate: string) =>
		Math.min(...backgrounds.map((background) => contrast(candidate, background)));
	if (worst(foreground) >= minimum) return foreground;
	const target = worst('#000000') >= worst('#FFFFFF') ? '#000000' : '#FFFFFF';
	for (let amount = 0.04; amount <= 1.0001; amount += 0.04) {
		const candidate = mix(foreground, target, amount);
		if (worst(candidate) >= minimum) return candidate;
	}
	return target;
}

function smooth(value: number): number {
	const first = value * value * (3 - 2 * value);
	return first * first * (3 - 2 * first);
}

function phaseAt(hour: number): Phase {
	if (hour >= 5 && hour < 8) return 'dawn';
	if (hour >= 8 && hour < 16.5) return 'day';
	if (hour >= 16.5 && hour < 19.5) return 'golden';
	return 'night';
}

function paletteAt(theme: Theme, hour: number): Palette {
	let index = 0;
	while (index < stops.length - 2 && hour >= stops[index + 1][0]) index += 1;
	const [fromHour, fromPhase] = stops[index];
	const [toHour, toPhase] = stops[index + 1];
	const amount = toHour === fromHour ? 0 : smooth(Math.max(0, Math.min(1, (hour - fromHour) / (toHour - fromHour))));
	const from = palettes[theme][fromPhase];
	const to = palettes[theme][toPhase];
	const colors: Palette = {};
	keys.forEach((key, colorIndex) => {
		colors[key] = mix(from[colorIndex], to[colorIndex], amount);
	});

	const canvas = colors['--bg-canvas'];
	const surface = colors['--bg-surface'];
	const elevated = colors['--bg-elevated'];
	const backgrounds = [canvas, surface, elevated];
	const accentSoft = (accent: string) => mix(surface, accent, 0.11);
	const dangerSoft = mix(surface, '#C0392B', 0.12);

	colors['--text-primary'] = ensureContrast(colors['--text-primary'], backgrounds, 8);
	colors['--text-secondary'] = ensureContrast(colors['--text-secondary'], backgrounds, 5.6);
	colors['--accent-primary'] = ensureContrast(
		colors['--accent-primary'],
		backgrounds.concat(accentSoft(colors['--accent-primary'])),
		4.8
	);
	colors['--accent-solar'] = ensureContrast(colors['--accent-solar'], backgrounds, 2.5);
	const text = colors['--text-primary'];
	const solarSoft = mix(surface, colors['--accent-solar'], 0.15);
	colors['--ink-3'] = ensureContrast(mix(colors['--text-secondary'], canvas, 0.1), backgrounds, 4.5);
	colors['--signal-ink'] = ensureContrast(
		mix(colors['--accent-solar'], text, 0.48),
		backgrounds.concat(solarSoft),
		4.5
	);
	colors['--danger'] = ensureContrast(
		mix('#C0392B', text, 0.32),
		backgrounds.concat(dangerSoft),
		4.5
	);
	colors['--on-accent'] =
		contrast('#FFFFFF', colors['--accent-primary']) >= contrast('#0A1410', colors['--accent-primary'])
			? '#FFFFFF'
			: '#0A1410';
	return colors;
}

function solarCoordinates(hour: number): { x: number; y: number; angle: number } {
	let x: number;
	let y: number;
	let angle: number;
	if (hour >= 5 && hour < 8) {
		const amount = (hour - 5) / 3;
		x = 88 - amount * 16;
		y = 95 - amount * 70;
		angle = 115 + amount * 45;
	} else if (hour >= 8 && hour < 16.5) {
		const amount = (hour - 8) / 8.5;
		x = 72 - amount * 44;
		y = -14 + (amount - 0.47) ** 2 * 160;
		angle = 160 + amount * 60;
	} else if (hour >= 16.5 && hour < 19.5) {
		const amount = (hour - 16.5) / 3;
		x = 28 - amount * 16;
		y = 26 + amount * 59;
		angle = 220 + amount * 40;
	} else {
		x = 50;
		y = -15;
		angle = 0;
	}
	return {
		x: Math.round(x * 10) / 10,
		y: Math.round(y * 10) / 10,
		angle: Math.round(angle)
	};
}

export function getPhaseLabel(mode: SunMode, hour = new Date().getHours()): string {
	return mode === 'auto' ? phaseLabels[phaseAt(hour)] : phaseLabels[mode];
}

export function applyCircadian(theme: Theme, mode: SunMode): void {
	if (typeof document === 'undefined') return;
	const hour =
		mode === 'auto'
			? new Date().getHours() + new Date().getMinutes() / 60
			: previewHour[mode];
	const root = document.documentElement;
	const phase = mode === 'auto' ? phaseAt(hour) : mode;
	const palette = paletteAt(theme, hour);
	Object.entries(palette).forEach(([name, value]) => root.style.setProperty(name, value));
	const sun = solarCoordinates(hour);
	root.style.setProperty('--sun-x', `${sun.x}%`);
	root.style.setProperty('--sun-y', `${sun.y}%`);
	root.style.setProperty('--sun-angle', `${sun.angle}deg`);
	root.setAttribute('data-solarpunk-theme', theme);
	root.setAttribute('data-phase', phase);
	root.setAttribute('data-sun-mode', mode);
	window.dispatchEvent(
		new CustomEvent('circadian:change', {
			detail: { theme, mode, phase, label: phaseLabels[phase] }
		})
	);
}
