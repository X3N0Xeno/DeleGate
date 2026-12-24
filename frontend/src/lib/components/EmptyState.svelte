<script lang="ts">
	import type { Snippet } from 'svelte';

	let { title, description, children }: { title: string; description: string; children?: Snippet } =
		$props();
</script>

<section class="empty">
	<h3>{title}</h3>
	<p>{description}</p>
	{#if children}<div class="empty-action">{@render children()}</div>{/if}
</section>

<style>
	.empty-action {
		margin-top: 7px;
	}
</style>
