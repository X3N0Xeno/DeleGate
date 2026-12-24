<script lang="ts">
	let {
		label,
		tone = 'neutral'
	}: {
		label: string;
		tone?: 'accent' | 'good' | 'warn' | 'danger' | 'neutral';
	} = $props();
</script>

<span class={tone === 'danger' ? 'flag flag-danger' : tone === 'accent' ? 'flag flag-accent' : 'flag'} data-tone={tone}>
	{label}
</span>
