<script lang="ts">
	import { updateTheme } from '#lib/api/settings';
	import type { Theme } from '#lib/api/types';
	import AuthThemeSwitcher from '#lib/components/AuthThemeSwitcher.svelte';
	import { prefsState, setThemeLocal } from '#lib/stores/preferences.svelte';
	import { notify } from '#lib/stores/toasts.svelte';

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

<AuthThemeSwitcher onThemeChange={chooseTheme} />
