<script lang="ts">
	import { onMount } from 'svelte';
	import { getProjects } from '#lib/api/projects';
	import { messageFromError } from '#lib/api/form-errors';
	import { projectsState, refreshProjects } from '#lib/stores/projects.svelte';

	let loading = $state(true);
	let error = $state('');

	onMount(async () => {
		try {
			if (projectsState.items.length === 0) await refreshProjects();
			else await getProjects().then((items) => (projectsState.items = items));
		} catch (reason) {
			error = messageFromError(reason, 'Projects could not be loaded.');
		} finally {
			loading = false;
		}
	});
</script>

<svelte:head>
	<title>Projects · DeleGate</title>
</svelte:head>

<header class="page-head">
	<div>
		<p class="eyebrow">Your workspaces</p>
		<h1 class="page-title">Projects</h1>
		<p class="page-sub">Only projects available to your account are listed here.</p>
	</div>
</header>

{#if loading}
	<p class="muted" aria-live="polite">Loading accessible projects…</p>
{:else if error}
	<div class="alert" role="alert">{error}</div>
{:else if projectsState.items.length}
	<div class="project-list">
		{#each projectsState.items as project (project.id)}
			<a class="project-row" href={`/projects/${project.id}`}>
				<div>
					<p class="eyebrow">{project.grove?.name ?? 'Workspace'} · {project.role}</p>
					<h2>{project.name}</h2>
					<p class="muted">{project.description || 'No description provided.'}</p>
				</div>
				<div class="project-progress">
					<strong>{project.progress_percent}%</strong>
					<span class="hint">{project.completed_count} / {project.task_count} complete</span>
				</div>
			</a>
		{/each}
	</div>
{:else}
	<section class="panel">
		<p class="panel-title">No accessible projects yet</p>
		<p class="muted">A Grove Admin can add you to a project.</p>
	</section>
{/if}

<style>
	.project-list {
		border-top: 1px solid var(--line);
	}

	.project-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 24px;
		padding: calc(var(--row-pad) + 10px) 4px;
		border-bottom: 1px solid var(--line);
		color: var(--ink);
	}

	.project-row:hover {
		background: color-mix(in srgb, var(--surface) 60%, transparent);
		text-decoration: none;
	}

	.project-row h2 {
		margin-top: 5px;
		font: 600 var(--fs-md) / 1.3 var(--font-display);
	}

	.project-progress {
		display: grid;
		justify-items: end;
		gap: 3px;
		white-space: nowrap;
	}

	.project-progress strong {
		font: 700 var(--fs-lg) / 1 var(--font-display);
	}

	@media (max-width: 600px) {
		.project-row {
			align-items: start;
		}
	}
</style>
