<script lang="ts">
	let {
		label,
		tone = 'neutral'
	}: {
		label: string;
		tone?: 'accent' | 'good' | 'warn' | 'danger' | 'neutral';
	} = $props();
</script>

<span class="badge" data-tone={tone}>{label}</span>

<style>
	.badge {
		display: inline-flex;
		align-items: center;
		padding: 4px 8px;
		border: 1px solid var(--line);
		border-radius: 999px;
		background: var(--sunken);
		color: var(--ink-2);
		font: 600 0.67rem / 1.2 var(--font-mono);
		letter-spacing: 0.02em;
		white-space: nowrap;
	}

	.badge[data-tone='accent'] {
		border-color: color-mix(in srgb, var(--accent) 35%, var(--line));
		background: var(--accent-soft);
		color: var(--accent);
	}

	.badge[data-tone='good'] {
		border-color: color-mix(in srgb, var(--accent) 35%, var(--line));
		background: var(--accent-soft);
		color: var(--accent);
	}

	.badge[data-tone='warn'] {
		border-color: color-mix(in srgb, var(--signal) 40%, var(--line));
		background: var(--signal-soft);
		color: var(--signal-ink);
	}

	.badge[data-tone='danger'] {
		border-color: color-mix(in srgb, var(--danger) 32%, var(--line));
		background: var(--danger-soft);
		color: var(--danger);
	}
</style>
