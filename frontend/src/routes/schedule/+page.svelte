<script lang="ts">
	import { onMount } from 'svelte';
	import { getSchedule } from '#lib/api/schedule';
	import { messageFromError } from '#lib/api/form-errors';
	import type { ScheduleResponse } from '#lib/api/types';

	let schedule = $state<ScheduleResponse | null>(null);
	let loading = $state(true);
	let error = $state('');

	onMount(async () => {
		try {
			schedule = await getSchedule();
		} catch (reason) {
			error = messageFromError(reason, 'The schedule could not be loaded.');
		} finally {
			loading = false;
		}
	});
</script>

<svelte:head>
	<title>Schedule · DeleGate</title>
</svelte:head>

<header class="page-head">
	<div>
		<p class="eyebrow">Time and milestones</p>
		<h1 class="page-title">Schedule</h1>
		<p class="page-sub">A date-range connection to your accessible projects. The calendar view is planned for a later phase.</p>
	</div>
</header>

<section class="panel placeholder-panel" aria-live="polite">
	{#if loading}
		<p class="muted">Reading the current schedule…</p>
	{:else if error}
		<div class="alert" role="alert">{error}</div>
	{:else if schedule}
		<p class="eyebrow">Live from the API</p>
		<div class="placeholder-stat">
			<strong>{schedule.tasks.length}</strong>
			<span class="muted">dated tasks in this window</span>
		</div>
		<p class="hint mono">{schedule.start} — {schedule.end}</p>
	{/if}
</section>

<style>
	.placeholder-panel {
		max-width: 700px;
	}
</style>
