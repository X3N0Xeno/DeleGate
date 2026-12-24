<script lang="ts">
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import { getProject } from '#lib/api/projects';
	import { messageFromError } from '#lib/api/form-errors';
	import type { ProjectSummary } from '#lib/api/types';

	let project = $state<ProjectSummary | null>(null);
	let loading = $state(true);
	let error = $state('');

	onMount(async () => {
		const id = Number(page.params.id);
		if (!Number.isSafeInteger(id) || id < 1) {
			error = 'The project ID is invalid.';
			loading = false;
			return;
		}
		try {
			project = await getProject(id);
		} catch (reason) {
			error = messageFromError(reason, 'This project could not be loaded.');
		} finally {
			loading = false;
		}
	});
</script>

<svelte:head>
	<title>{project?.name ?? 'Project'} · DeleGate</title>
</svelte:head>

{#if loading}
	<p class="muted" aria-live="polite">Loading project…</p>
{:else if error}
	<div class="alert" role="alert">{error}</div>
{:else if project}
	<header class="page-head">
		<div>
			<p class="eyebrow">{project.grove?.name ?? 'Workspace'} · {project.role}</p>
			<h1 class="page-title">{project.name}</h1>
			<p class="page-sub">{project.description || 'No description provided.'}</p>
		</div>
	</header>
	<section class="panel project-placeholder">
		<p class="eyebrow">Project connection</p>
		<div class="placeholder-stat">
			<strong>{project.task_count}</strong>
			<span class="muted">tasks · {project.completed_count} complete</span>
		</div>
		<p class="hint">Board, pool, and task interactions are intentionally reserved for a later frontend phase.</p>
		<a href="/projects">← All projects</a>
	</section>
{/if}

<style>
	.project-placeholder {
		display: grid;
		max-width: 700px;
		gap: 12px;
	}
</style>
