<script lang="ts">
	import type { SunMode } from '#lib/api/types';
	import { setSunMode, prefsState } from '#lib/stores/preferences.svelte';
	import { getPhaseLabel } from '#lib/styles/circadian';

	const modes: Array<{ value: SunMode; label: string; detail?: string }> = [
		{ value: 'auto', label: 'Auto', detail: 'live sun' },
		{ value: 'dawn', label: 'Dawn' },
		{ value: 'day', label: 'Solar day' },
		{ value: 'golden', label: 'Golden hour' },
		{ value: 'night', label: 'Bio-Night' }
	];
</script>

<div class="sun-control">
	<span class="eyebrow">Light · {getPhaseLabel(prefsState.sunMode)}</span>
	<div class="sun-pills" role="radiogroup" aria-label="Time of day">
		{#each modes as mode}
			<button
				type="button"
				class="pill"
				role="radio"
				aria-checked={prefsState.sunMode === mode.value}
				tabindex={prefsState.sunMode === mode.value ? 0 : -1}
				onclick={() => setSunMode(mode.value)}
			>
				{mode.label}{#if mode.detail}<small> {mode.detail}</small>{/if}
			</button>
		{/each}
	</div>
</div>
