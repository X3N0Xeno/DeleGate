<script lang="ts">
	import { prefsState } from '#lib/stores/preferences.svelte';

	let { value, label = 'Project progress' }: { value: number; label?: string } = $props();
	let normalized = $derived(Math.min(100, Math.max(0, Math.round(value))));
</script>

<div class={prefsState.compactView ? 'progress compact' : 'progress'}>
	<div
		class="track"
		role="progressbar"
		aria-label={label}
		aria-valuemin="0"
		aria-valuemax="100"
		aria-valuenow={normalized}
	>
		<span style={`width: ${normalized}%`}></span>
	</div>
	<span class="value">{normalized}%</span>
</div>

<style>
	.progress {
		display: flex;
		align-items: center;
		gap: 9px;
	}

	.track {
		height: 7px;
		flex: 1;
		overflow: hidden;
		border-radius: 999px;
		background: var(--sunken);
	}

	.track span {
		display: block;
		height: 100%;
		border-radius: inherit;
		background: linear-gradient(90deg, var(--accent), var(--signal));
		transition: width var(--dur) var(--ease);
	}

	.value {
		min-width: 36px;
		color: var(--ink-2);
		font: 600 var(--fs-xs) / 1 var(--font-mono);
		text-align: right;
	}

	.compact .track {
		height: 5px;
	}
</style>
