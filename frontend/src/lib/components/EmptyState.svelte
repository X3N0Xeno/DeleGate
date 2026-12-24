<script lang="ts">
	import type { Snippet } from 'svelte';

	let { title, description, children }: { title: string; description: string; children?: Snippet } =
		$props();
</script>

<section class="empty-state">
	<span class="orbit" aria-hidden="true">✳</span>
	<h2>{title}</h2>
	<p>{description}</p>
	{#if children}<div class="empty-action">{@render children()}</div>{/if}
</section>

<style>
	.empty-state {
		display: grid;
		justify-items: start;
		gap: 9px;
		padding: clamp(22px, 4vw, 34px);
		border: 1px dashed var(--line-strong);
		border-radius: var(--r-lg);
		background: color-mix(in srgb, var(--surface) 66%, transparent);
	}

	.orbit {
		color: var(--signal);
		font: 600 1.1rem / 1 var(--font-serif);
	}

	h2 {
		font: 700 var(--fs-md) / 1.25 var(--font-display);
	}

	p {
		max-width: 58ch;
		color: var(--ink-2);
		font-size: var(--fs-sm);
	}

	.empty-action {
		margin-top: 7px;
	}
</style>
