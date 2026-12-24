<script lang="ts">
	let { rows = 3 }: { rows?: number } = $props();
</script>

<div class="skeleton-list" aria-label="Loading" aria-busy="true">
	{#each Array.from({ length: rows }) as _, index}
		<div class="skeleton-row" style={`--row-index: ${index}`}>
			<span></span>
			<span></span>
			<span></span>
		</div>
	{/each}
</div>

<style>
	.skeleton-list {
		display: grid;
		gap: 10px;
	}

	.skeleton-row {
		display: grid;
		grid-template-columns: minmax(0, 1fr) 22% 12%;
		gap: 14px;
		padding: var(--row-pad);
		border: 1px solid var(--line);
		border-radius: var(--r);
	}

	.skeleton-row span {
		height: 11px;
		border-radius: 999px;
		background: linear-gradient(90deg, var(--sunken), var(--surface), var(--sunken));
		background-size: 200% 100%;
		animation: shimmer 1.2s ease-in-out infinite;
		animation-delay: calc(var(--row-index) * 80ms);
	}

	@keyframes shimmer {
		to {
			background-position: -200% 0;
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.skeleton-row span {
			animation: none;
		}
	}
</style>
