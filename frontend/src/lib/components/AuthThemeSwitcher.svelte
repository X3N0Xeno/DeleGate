<script lang="ts">
	import type { Theme } from '#lib/api/types';
	import { prefsState, setThemeLocal } from '#lib/stores/preferences.svelte';

	const themes: Array<{ value: Theme; label: string }> = [
		{ value: 'aether', label: 'Aether Atrium' },
		{ value: 'terrace', label: 'Terrace Canopy' },
		{ value: 'mist', label: 'Mist Conservatory' }
	];

	function moveTheme(event: KeyboardEvent, currentTheme: Theme): void {
		if (!['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(event.key)) return;
		event.preventDefault();
		const offset = event.key === 'ArrowLeft' || event.key === 'ArrowUp' ? -1 : 1;
		const current = themes.findIndex((theme) => theme.value === currentTheme);
		const next = themes[(current + offset + themes.length) % themes.length];
		setThemeLocal(next.value);
		document.getElementById(`auth-theme-${next.value}`)?.focus();
	}
</script>

<div class="swatches" role="radiogroup" aria-label="Solarpunk theme">
	{#each themes as theme}
		<button
			type="button"
			id={`auth-theme-${theme.value}`}
			class="swatch"
			role="radio"
			data-swatch={theme.value}
			aria-label={theme.label}
			title={theme.label}
			aria-checked={prefsState.theme === theme.value}
			tabindex={prefsState.theme === theme.value ? 0 : -1}
			onclick={() => setThemeLocal(theme.value)}
			onkeydown={(event) => moveTheme(event, theme.value)}
		></button>
	{/each}
</div>
