<script lang="ts">
	import { updateTheme } from '#lib/api/settings';
	import type { Theme } from '#lib/api/types';
	import { setThemeLocal, prefsState } from '#lib/stores/preferences.svelte';
	import { notify } from '#lib/stores/toasts.svelte';

	const themes: Array<{ value: Theme; label: string; note: string }> = [
		{ value: 'aether', label: 'Aether Atrium', note: 'Ivory, lush emerald botanical & brass' },
		{ value: 'terrace', label: 'Terrace Canopy', note: 'Desert sand, burnt terracotta & espresso' },
		{ value: 'mist', label: 'Mist Conservatory', note: 'Glacial mist, electric cyan & abyssal navy' }
	];

	async function chooseTheme(theme: Theme): Promise<void> {
		const previous = prefsState.theme;
		setThemeLocal(theme);
		try {
			await updateTheme(theme);
		} catch (error) {
			setThemeLocal(previous);
			notify(error instanceof Error ? error.message : 'Theme could not be saved.', 'error');
		}
	}
</script>

<div class="theme-grid" role="radiogroup" aria-label="Theme">
	{#each themes as theme}
		<button
			type="button"
			class="theme-choice"
			data-swatch={theme.value}
			role="radio"
			aria-checked={prefsState.theme === theme.value}
			onclick={() => chooseTheme(theme.value)}
		>
			<span class="theme-strip" aria-hidden="true"><span></span><span></span><span></span><span></span></span>
			<span>
				<strong>{theme.label}</strong>
				<small class="hint">{theme.note}</small>
			</span>
		</button>
	{/each}
</div>
