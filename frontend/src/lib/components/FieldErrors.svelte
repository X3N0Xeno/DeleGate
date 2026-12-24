<script lang="ts">
	import { fieldMessages } from '#lib/api/form-errors';

	let { error, field }: { error: unknown; field: string } = $props();
	let messages = $derived(fieldMessages(error, field));
</script>

{#if messages.length}
	<ul class="field-errors" aria-live="polite">
		{#each messages as message}
			<li>{message}</li>
		{/each}
	</ul>
{/if}

<style>
	.field-errors {
		display: grid;
		gap: 3px;
		margin: 0;
		padding-left: 18px;
		color: var(--danger);
		font-size: var(--fs-xs);
	}
</style>
