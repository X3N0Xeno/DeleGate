<script lang="ts">
	let { message, retry }: { message: string; retry?: () => void } = $props();
</script>

<div class="note note-danger error-banner" role="alert">
	<span>{message}</span>
	{#if retry}
		<button class="btn btn-quiet" type="button" onclick={retry}>Try again</button>
	{/if}
</div>

<style>
	.error-banner {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 14px;
	}
</style>
