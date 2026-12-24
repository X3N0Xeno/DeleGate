<script lang="ts">
	import { prefsState } from '#lib/stores/preferences.svelte';

	let { value, label = 'Project progress' }: { value: number; label?: string } = $props();
	let normalized = $derived(Math.min(100, Math.max(0, Math.round(value))));
</script>

<div class={prefsState.compactView ? 'progress-line compact' : 'progress-line'}>
	<div
		class="meter"
		role="progressbar"
		aria-label={label}
		aria-valuemin="0"
		aria-valuemax="100"
		aria-valuenow={normalized}
	>
		<span style={`--v: ${normalized}`}></span>
	</div>
</div>
