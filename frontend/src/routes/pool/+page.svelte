<script lang="ts">
	import { onMount } from 'svelte';
	import { getPool } from '#lib/api/tasks';
	import { messageFromError } from '#lib/api/form-errors';
	import type { Task } from '#lib/api/types';

	let tasks = $state<Task[]>([]);
	let loading = $state(true);
	let error = $state('');

	onMount(async () => {
		try {
			tasks = await getPool();
		} catch (reason) {
			error = messageFromError(reason, 'The task pool could not be loaded.');
		} finally {
			loading = false;
		}
	});
</script>

<svelte:head>
	<title>Pool · DeleGate</title>
</svelte:head>

<header class="page-head">
	<div>
		<p class="eyebrow">Open work</p>
		<h1 class="page-title">Task pool</h1>
		<p class="page-sub">A connected view of available work. The interactive pool is planned for a later phase.</p>
	</div>
</header>

<section class="panel placeholder-panel" aria-live="polite">
	{#if loading}
		<p class="muted">Checking accessible projects…</p>
	{:else if error}
		<div class="alert" role="alert">{error}</div>
	{:else}
		<p class="eyebrow">Live from the API</p>
		<div class="placeholder-stat">
			<strong>{tasks.length}</strong>
			<span class="muted">open tasks available to you</span>
		</div>
		<p class="hint">Task cards and claiming controls will arrive with the board phase.</p>
	{/if}
</section>

<style>
	.placeholder-panel {
		max-width: 700px;
	}
</style>
