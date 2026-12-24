<script lang="ts">
	import { onMount } from 'svelte';
	import {
		addTaskComment,
		addTaskLink,
		claimTask,
		deleteTask,
		deleteTaskLink,
		getTask,
		updateBlocker,
		updateTask,
		updateTaskStatus
	} from '#lib/api/tasks';
	import { getProjectBoard, getProjectSprints } from '#lib/api/projects';
	import { messageFromError } from '#lib/api/form-errors';
	import type { Gate, ProjectRole, Sprint, TaskDetail, TaskStatus } from '#lib/api/types';
	import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
	import EmptyState from '#lib/components/EmptyState.svelte';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import FieldErrors from '#lib/components/FieldErrors.svelte';
	import LoadingSkeleton from '#lib/components/LoadingSkeleton.svelte';
	import Modal from '#lib/components/Modal.svelte';
	import StatusBadge from '#lib/components/StatusBadge.svelte';
	import { authState } from '#lib/stores/auth.svelte';
	import { notify } from '#lib/stores/toasts.svelte';
	import { projectsState } from '#lib/stores/projects.svelte';

	interface Props {
		taskId: number;
		onClose: () => void;
		onUpdated?: (task: TaskDetail) => void | Promise<void>;
		onDeleted?: (taskId: number) => void | Promise<void>;
	}

	let { taskId, onClose, onUpdated, onDeleted }: Props = $props();
	const statuses: TaskStatus[] = ['OPEN', 'CLAIMED', 'IN_PROGRESS', 'IN_REVIEW', 'COMPLETED'];

	let task = $state<TaskDetail | null>(null);
	let loading = $state(true);
	let error = $state('');
	let busyAction = $state('');
	let mutationError = $state<unknown>(null);
	let editError = $state<unknown>(null);
	let commentError = $state<unknown>(null);
	let linkError = $state<unknown>(null);
	let blockerError = $state<unknown>(null);
	let editOpen = $state(false);
	let deleteOpen = $state(false);
	let linkDeleteId = $state<number | null>(null);
	let boardGates = $state<Gate[]>([]);
	let sprints = $state<Sprint[]>([]);
	let editorOptionsError = $state('');
	let editForm = $state({
		title: '',
		description: '',
		priority: 'MED' as TaskDetail['priority'],
		effort_points: 3,
		gate_id: 0,
		sprint_id: null as number | null,
		start_date: '',
		due_date: '',
		target_release_date: '',
		is_multiclaimable: false,
		progress_notes: ''
	});
	let commentDraft = $state('');
	let linkUrl = $state('');
	let linkTitle = $state('');
	let blockerDraft = $state(false);
	let blockerNoteDraft = $state('');

	let project = $derived(
		task ? projectsState.items.find((item) => item.id === task?.project_id) ?? null : null
	);
	let projectRole: ProjectRole = $derived(project?.role ?? 'MEMBER');
	let canManage = $derived(['GROVE_ADMIN', 'OWNER', 'MANAGER'].includes(projectRole));
	let userId = $derived(authState.me?.user.id ?? null);
	let isAssigned = $derived(task !== null && task.claimed_by?.id === userId);
	let canEdit = $derived(canManage || isAssigned);
	let canEditLinks = $derived(canManage || isAssigned);
	let canEditBlocker = $derived(canManage || isAssigned);
	let canClaim = $derived(task !== null && task.status === 'OPEN' && task.claimed_by === null);
	let canTransition = $derived(task !== null && (canManage || isAssigned));
	let transitionOptions = $derived(
		statuses.filter(
			(status) =>
				status !== 'COMPLETED' ||
				task?.status === 'COMPLETED' ||
				(canManage && task?.status === 'IN_REVIEW')
		)
	);

	onMount(() => {
		void loadTask();
	});

	async function loadTask(): Promise<void> {
		loading = true;
		error = '';
		try {
			task = await getTask(taskId);
			syncDrafts();
			void loadEditorOptions(task.project_id);
		} catch (reason) {
			error = messageFromError(reason, 'Task details could not be loaded.');
		} finally {
			loading = false;
		}
	}

	async function loadEditorOptions(projectId: number): Promise<void> {
		const tasks: Promise<unknown>[] = [
			getProjectBoard(projectId).then((board) => (boardGates = board.gates)),
			getProjectSprints(projectId).then((values) => (sprints = values))
		];
		try {
			await Promise.all(tasks);
			editorOptionsError = '';
		} catch (reason) {
			editorOptionsError = messageFromError(reason, 'Gate and sprint options could not be loaded.');
		}
	}

	function syncDrafts(): void {
		if (!task) return;
		editForm = {
			title: task.title,
			description: task.description,
			priority: task.priority,
			effort_points: task.effort_points,
			gate_id: task.gate?.id ?? 0,
			sprint_id: task.sprint_id,
			start_date: task.start_date ?? '',
			due_date: task.due_date ?? '',
			target_release_date: task.target_release_date ?? '',
			is_multiclaimable: task.is_multiclaimable,
			progress_notes: task.progress_notes
		};
		blockerDraft = task.is_blocked;
		blockerNoteDraft = task.blocker_note;
	}

	async function refreshAfterMutation(): Promise<void> {
		try {
			task = await getTask(taskId);
			syncDrafts();
			if (task) await onUpdated?.(task);
		} catch (reason) {
			notify(
				`The change was saved, but task details could not be refreshed: ${messageFromError(reason, 'refresh failed.')}`,
				'warning'
			);
		}
	}

	async function claim(): Promise<void> {
		if (!task) return;
		busyAction = 'claim';
		mutationError = null;
		try {
			await claimTask(task.id);
			await refreshAfterMutation();
			notify('Task claimed.', 'success');
		} catch (reason) {
			mutationError = reason;
			notify(messageFromError(reason, 'Task could not be claimed.'), 'error');
		} finally {
			busyAction = '';
		}
	}

	async function transition(event: Event): Promise<void> {
		if (!task) return;
		const status = (event.currentTarget as HTMLSelectElement).value as TaskStatus;
		const original = task;
		mutationError = null;
		busyAction = 'status';
		task = { ...task, status };
		void Promise.resolve(onUpdated?.(task)).catch((callbackError: unknown) => {
			notify(messageFromError(callbackError, 'The board could not be refreshed.'), 'warning');
		});
		try {
			await updateTaskStatus(task.id, status);
		} catch (reason) {
			task = original;
			void Promise.resolve(onUpdated?.(original)).catch((callbackError: unknown) => {
				notify(messageFromError(callbackError, 'The board could not be refreshed.'), 'warning');
			});
			mutationError = reason;
			notify(messageFromError(reason, 'Status update rejected.'), 'error');
			try {
				await refreshAfterMutation();
			} catch {
				// Keep the restored task if a subsequent refresh is also unavailable.
			}
			return;
		} finally {
			busyAction = '';
		}
		await refreshAfterMutation();
	}

	async function saveEdit(event: SubmitEvent): Promise<void> {
		event.preventDefault();
		if (!task) return;
		busyAction = 'edit';
		editError = null;
		try {
			const changes = canManage
				? {
						title: editForm.title,
						description: editForm.description,
						priority: editForm.priority,
						effort_points: Number(editForm.effort_points),
						gate_id: Number(editForm.gate_id),
						sprint_id: editForm.sprint_id,
						start_date: editForm.start_date || null,
						due_date: editForm.due_date || null,
						target_release_date: editForm.target_release_date || null,
						is_multiclaimable: editForm.is_multiclaimable,
						progress_notes: editForm.progress_notes
					}
				: { progress_notes: editForm.progress_notes };
			await updateTask(task.id, changes);
			await refreshAfterMutation();
			editOpen = false;
			notify(canManage ? 'Task updated.' : 'Progress notes saved.', 'success');
		} catch (reason) {
			editError = reason;
		} finally {
			busyAction = '';
		}
	}

	async function removeTask(): Promise<void> {
		if (!task) return;
		try {
			await deleteTask(task.id);
			await onDeleted?.(task.id);
			onClose();
			notify('Task deleted.', 'success');
		} catch (reason) {
			mutationError = reason;
			notify(messageFromError(reason, 'Task could not be deleted.'), 'error');
		}
	}

	async function saveBlocker(event: SubmitEvent): Promise<void> {
		event.preventDefault();
		if (!task) return;
		busyAction = 'blocker';
		blockerError = null;
		try {
			await updateBlocker(task.id, {
				is_blocked: blockerDraft,
				blocker_note: blockerDraft ? blockerNoteDraft : ''
			});
			await refreshAfterMutation();
			notify('Blocker updated.', 'success');
		} catch (reason) {
			blockerError = reason;
		} finally {
			busyAction = '';
		}
	}

	async function postComment(event: SubmitEvent): Promise<void> {
		event.preventDefault();
		if (!task) return;
		busyAction = 'comment';
		commentError = null;
		try {
			await addTaskComment(task.id, commentDraft);
			commentDraft = '';
			await refreshAfterMutation();
		} catch (reason) {
			commentError = reason;
		} finally {
			busyAction = '';
		}
	}

	async function postLink(event: SubmitEvent): Promise<void> {
		event.preventDefault();
		if (!task) return;
		busyAction = 'link';
		linkError = null;
		try {
			await addTaskLink(task.id, { url: linkUrl, title: linkTitle });
			linkUrl = '';
			linkTitle = '';
			await refreshAfterMutation();
			notify('Link added.', 'success');
		} catch (reason) {
			linkError = reason;
		} finally {
			busyAction = '';
		}
	}

	async function removeLink(): Promise<void> {
		if (!task || linkDeleteId === null) return;
		const id = linkDeleteId;
		try {
			await deleteTaskLink(task.id, id);
			linkDeleteId = null;
			await refreshAfterMutation();
			notify('Link removed.', 'success');
		} catch (reason) {
			linkError = reason;
		}
	}

	function formatDate(value: string | null): string {
		if (!value) return 'Not set';
		return new Date(`${value}T00:00:00`).toLocaleDateString(undefined, {
			year: 'numeric',
			month: 'short',
			day: 'numeric'
		});
	}

	function statusTone(status: TaskStatus): 'accent' | 'good' | 'warn' | 'neutral' {
		if (status === 'COMPLETED') return 'good';
		if (status === 'IN_REVIEW') return 'warn';
		if (status === 'IN_PROGRESS') return 'accent';
		return 'neutral';
	}
</script>

<Modal title={task?.title ?? 'Task details'} description="Task details and project workflow" mode="drawer" {onClose}>
	{#if loading}
		<LoadingSkeleton rows={5} />
	{:else if error}
		<ErrorBanner message={error} retry={() => void loadTask()} />
	{:else if task}
		<div class="task-drawer">
			{#if mutationError}
				<ErrorBanner message={messageFromError(mutationError, 'The requested action was rejected.')} />
			{/if}

			<header class="task-heading">
				<div class="badges">
					<StatusBadge label={task.status.replace('_', ' ')} tone={statusTone(task.status)} />
					<StatusBadge label={task.priority} tone={task.priority === 'CRIT' || task.priority === 'HIGH' ? 'warn' : 'neutral'} />
					{#if task.is_blocked}<StatusBadge label="Blocked" tone="danger" />{/if}
				</div>
				<p class="eyebrow">{project?.name ?? `Project #${task.project_id}`} · {task.gate?.name ?? 'No gate'}</p>
			</header>

			<p class="task-description">{task.description || 'No description provided.'}</p>

			<section class="metadata-grid" aria-label="Task metadata">
				<div><span>Assignee</span><strong>{task.claimed_by?.full_name ?? 'Unclaimed'}</strong></div>
				<div><span>Effort</span><strong>{task.effort_points} points</strong></div>
				<div><span>Start</span><strong>{formatDate(task.start_date)}</strong></div>
				<div><span>Due</span><strong>{formatDate(task.due_date)}</strong></div>
				<div><span>Release target</span><strong>{formatDate(task.target_release_date)}</strong></div>
				<div><span>Sprint</span><strong>{sprints.find((sprint) => sprint.id === task?.sprint_id)?.name ?? (task.sprint_id ? `Sprint #${task.sprint_id}` : 'None')}</strong></div>
			</section>

			{#if task.gate}
				<section class="context-panel">
					<div class="context-heading">
						<h3>Gate {task.gate.order} · {task.gate.name}</h3>
						<StatusBadge label={task.gate.is_passed ? 'Passed' : task.gate.is_unlocked ? 'Unlocked' : 'Locked'} tone={task.gate.is_passed ? 'good' : task.gate.is_unlocked ? 'accent' : 'neutral'} />
					</div>
					{#if task.gate.exit_criteria}<p class="muted">{task.gate.exit_criteria}</p>{/if}
				</section>
			{/if}

			{#if canClaim || canTransition || canEdit}
				<section class="action-row" aria-label="Task actions">
					{#if canClaim}
						<button class="button" type="button" disabled={busyAction !== ''} onclick={() => void claim()}>
							{busyAction === 'claim' ? 'Claiming…' : 'Claim task'}
						</button>
					{/if}
					{#if canTransition}
						<label class="field status-action">
							<span>Change status</span>
							<select class="select" value={task.status} disabled={busyAction !== ''} onchange={transition}>
								{#each transitionOptions as status (status)}
									<option value={status}>{status.replace('_', ' ')}</option>
								{/each}
							</select>
						</label>
					{/if}
					{#if canEdit}
						<button class="button button-quiet" type="button" onclick={() => (editOpen = true)}>
							{canManage ? 'Edit task' : 'Edit progress notes'}
						</button>
					{/if}
					{#if canManage}
						<button class="button button-quiet delete-button" type="button" onclick={() => (deleteOpen = true)}>Delete</button>
					{/if}
				</section>
			{/if}

			<form class="section-card blocker-panel" onsubmit={saveBlocker}>
				<div class="section-heading">
					<div><p class="eyebrow">Work status</p><h3>Blocker</h3></div>
					{#if task.is_blocked}<StatusBadge label="Blocked" tone="danger" />{/if}
				</div>
				{#if blockerError}<ErrorBanner message={messageFromError(blockerError, 'Blocker could not be updated.')} />{/if}
				<label class="check-row">
					<input type="checkbox" bind:checked={blockerDraft} disabled={!canEditBlocker || busyAction !== ''} />
					<span>Task is blocked</span>
				</label>
				{#if blockerDraft}
					<div class="field">
						<label for="blocker-note">Blocker note</label>
						<textarea id="blocker-note" class="textarea" bind:value={blockerNoteDraft} disabled={!canEditBlocker || busyAction !== ''}></textarea>
						<FieldErrors error={blockerError} field="blocker_note" />
					</div>
				{/if}
				{#if canEditBlocker}
					<button class="button button-quiet" type="submit" disabled={busyAction !== ''}>
						{busyAction === 'blocker' ? 'Saving…' : 'Save blocker'}
					</button>
				{:else if task.blocker_note}
					<p class="muted">{task.blocker_note}</p>
				{/if}
			</form>

			<section class="section-card">
				<div class="section-heading">
					<div><p class="eyebrow">References</p><h3>Links <span class="count">{task.links.length}</span></h3></div>
				</div>
				{#if task.links.length}
					<ul class="link-list">
						{#each task.links as link (link.id)}
							<li>
								<a href={link.url} target="_blank" rel="noopener noreferrer">{link.title || link.url}</a>
								{#if canEditLinks}
									<button class="text-button" type="button" aria-label={`Remove link ${link.title || link.url}`} onclick={() => (linkDeleteId = link.id)}>Remove</button>
								{/if}
							</li>
						{/each}
					</ul>
				{:else}
					<p class="hint">No links attached.</p>
				{/if}
				{#if canEditLinks}
					<form class="form-stack add-link" onsubmit={postLink}>
						{#if linkError}<ErrorBanner message={messageFromError(linkError, 'Link could not be saved.')} />{/if}
						<div class="field">
							<label for="link-url">URL</label>
							<input id="link-url" class="input" type="url" bind:value={linkUrl} required placeholder="https://" />
							<FieldErrors error={linkError} field="url" />
						</div>
						<div class="field">
							<label for="link-title">Title <span class="hint">Optional</span></label>
							<input id="link-title" class="input" bind:value={linkTitle} />
						</div>
						<button class="button button-quiet" type="submit" disabled={busyAction !== ''}>{busyAction === 'link' ? 'Adding…' : 'Add link'}</button>
					</form>
				{/if}
			</section>

			<section class="section-card comments-panel">
				<div class="section-heading">
					<div><p class="eyebrow">Conversation</p><h3>Comments <span class="count">{task.comments.length}</span></h3></div>
				</div>
				{#if task.comments.length}
					<ul class="comment-list">
						{#each task.comments as comment (comment.id)}
							<li>
								<div class="comment-meta"><strong>{comment.author.full_name}</strong><time datetime={comment.created_at}>{new Date(comment.created_at).toLocaleString()}</time></div>
								<p>{comment.body}</p>
							</li>
						{/each}
					</ul>
				{:else}
					<EmptyState title="Start the conversation" description="Comments are visible to people who can access this project." />
				{/if}
				<form class="form-stack" onsubmit={postComment}>
					{#if commentError}<ErrorBanner message={messageFromError(commentError, 'Comment could not be posted.')} />{/if}
					<div class="field">
						<label for="comment-body">Add a comment</label>
						<textarea id="comment-body" class="textarea" bind:value={commentDraft} required></textarea>
						<FieldErrors error={commentError} field="body" />
					</div>
					<button class="button" type="submit" disabled={busyAction !== ''}>{busyAction === 'comment' ? 'Posting…' : 'Post comment'}</button>
				</form>
			</section>
		</div>
	{/if}
</Modal>

{#if editOpen && task}
	<Modal title={canManage ? 'Edit task' : 'Update progress notes'} description="Changes are validated and saved by the project API." onClose={() => (editOpen = false)}>
		<form class="form-stack edit-form" onsubmit={saveEdit}>
			{#if editError}<ErrorBanner message={messageFromError(editError, 'Task could not be updated.')} />{/if}
			{#if canManage}
					{#if editorOptionsError}<ErrorBanner message={editorOptionsError} />{/if}
				<div class="field"><label for="edit-task-title">Title</label><input id="edit-task-title" class="input" bind:value={editForm.title} required /><FieldErrors error={editError} field="title" /></div>
				<div class="field"><label for="edit-task-description">Description</label><textarea id="edit-task-description" class="textarea" bind:value={editForm.description}></textarea><FieldErrors error={editError} field="description" /></div>
				<div class="form-grid">
					<div class="field"><label for="edit-task-priority">Priority</label><select id="edit-task-priority" class="select" bind:value={editForm.priority}><option>LOW</option><option>MED</option><option>HIGH</option><option>CRIT</option></select></div>
					<div class="field"><label for="edit-task-effort">Effort points</label><input id="edit-task-effort" class="input" type="number" min="1" step="1" bind:value={editForm.effort_points} required /><FieldErrors error={editError} field="effort_points" /></div>
				</div>
				<div class="form-grid">
					<div class="field"><label for="edit-task-gate">Gate</label><select id="edit-task-gate" class="select" bind:value={editForm.gate_id}>{#each boardGates as gate (gate.id)}<option value={gate.id}>{gate.order}. {gate.name}</option>{/each}</select><FieldErrors error={editError} field="gate_id" /></div>
					<div class="field"><label for="edit-task-sprint">Sprint</label><select id="edit-task-sprint" class="select" bind:value={editForm.sprint_id}><option value={null}>No sprint</option>{#each sprints as sprint (sprint.id)}<option value={sprint.id}>{sprint.name}</option>{/each}</select><FieldErrors error={editError} field="sprint_id" /></div>
				</div>
				<div class="form-grid">
					<div class="field"><label for="edit-task-start">Start date</label><input id="edit-task-start" class="input" type="date" bind:value={editForm.start_date} /><FieldErrors error={editError} field="start_date" /></div>
					<div class="field"><label for="edit-task-due">Due date</label><input id="edit-task-due" class="input" type="date" bind:value={editForm.due_date} /><FieldErrors error={editError} field="due_date" /></div>
				</div>
				<div class="field"><label for="edit-task-release">Target release date</label><input id="edit-task-release" class="input" type="date" bind:value={editForm.target_release_date} /><FieldErrors error={editError} field="target_release_date" /></div>
				<label class="check-row"><input type="checkbox" bind:checked={editForm.is_multiclaimable} /><span>Allow multiclaim</span></label>
			{/if}
			<div class="field"><label for="edit-task-progress">Progress notes</label><textarea id="edit-task-progress" class="textarea" bind:value={editForm.progress_notes}></textarea><FieldErrors error={editError} field="progress_notes" /></div>
			<div class="form-actions"><button class="button button-quiet" type="button" onclick={() => (editOpen = false)}>Cancel</button><button class="button" type="submit" disabled={busyAction === 'edit'}>{busyAction === 'edit' ? 'Saving…' : 'Save changes'}</button></div>
		</form>
	</Modal>
{/if}

{#if deleteOpen}
	<ConfirmDialog title="Delete task?" description={`“${task?.title ?? 'This task'}” and its associated details will be deleted.`} confirmLabel="Delete task" tone="danger" onClose={() => (deleteOpen = false)} onConfirm={removeTask} />
{/if}

{#if linkDeleteId !== null}
	<ConfirmDialog title="Remove this link?" description="The link will be removed from this task." confirmLabel="Remove link" tone="danger" onClose={() => (linkDeleteId = null)} onConfirm={removeLink}>
		{#if linkError}<ErrorBanner message={messageFromError(linkError, 'Link could not be removed.')} />{/if}
	</ConfirmDialog>
{/if}

<style>
	.task-drawer,
	.section-card,
	.form-stack,
	.metadata-grid,
	.context-panel {
		display: grid;
		gap: 14px;
	}

	.task-drawer {
		gap: 20px;
	}

	.task-heading {
		display: grid;
		gap: 9px;
	}

	.badges,
	.action-row,
	.section-heading,
	.context-heading,
	.comment-meta,
	.form-actions {
		display: flex;
		align-items: center;
		gap: 8px;
	}

	.badges,
	.action-row {
		flex-wrap: wrap;
	}

	.task-description {
		color: var(--ink-2);
		white-space: pre-wrap;
	}

	.metadata-grid {
		grid-template-columns: repeat(2, minmax(0, 1fr));
		padding: 14px;
		border: 1px solid var(--line);
		border-radius: var(--r);
		background: color-mix(in srgb, var(--sunken) 55%, transparent);
		gap: 14px;
	}

	.metadata-grid div {
		display: grid;
		gap: 3px;
	}

	.metadata-grid span,
	.status-action > span {
		color: var(--ink-3);
		font: 600 0.66rem / 1.2 var(--font-mono);
		text-transform: uppercase;
	}

	.metadata-grid strong {
		font-size: var(--fs-sm);
		font-weight: 600;
	}

	.context-panel,
	.section-card {
		padding: 15px;
		border: 1px solid var(--line);
		border-radius: var(--r);
		background: color-mix(in srgb, var(--surface) 75%, transparent);
	}

	.context-heading,
	.section-heading {
		justify-content: space-between;
		flex-wrap: wrap;
	}

	.context-heading h3,
	.section-heading h3 {
		font: 700 var(--fs-sm) / 1.2 var(--font-display);
	}

	.section-heading {
		align-items: start;
	}

	.section-heading h3 {
		margin-top: 3px;
		font-size: var(--fs-md);
	}

	.count {
		color: var(--ink-3);
		font: 500 var(--fs-xs) / 1 var(--font-mono);
	}

	.context-panel .muted {
		font-size: var(--fs-sm);
	}

	.status-action {
		width: min(230px, 100%);
	}

	.delete-button {
		color: var(--danger);
	}

	.check-row {
		display: flex;
		align-items: center;
		gap: 9px;
		font-size: var(--fs-sm);
	}

	.check-row input {
		accent-color: var(--accent);
	}

	.link-list,
	.comment-list {
		display: grid;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.link-list li {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
		padding: 8px 0;
		border-bottom: 1px solid var(--line);
	}

	.link-list a {
		overflow-wrap: anywhere;
		font-size: var(--fs-sm);
	}

	.text-button {
		padding: 4px;
		border: 0;
		background: transparent;
		color: var(--danger);
		font-size: var(--fs-xs);
	}

	.add-link {
		padding-top: 12px;
		border-top: 1px solid var(--line);
	}

	.comment-list {
		gap: 12px;
	}

	.comment-list li {
		padding: 12px;
		border-left: 2px solid var(--line);
		background: color-mix(in srgb, var(--sunken) 48%, transparent);
	}

	.comment-meta {
		justify-content: space-between;
		flex-wrap: wrap;
		font-size: var(--fs-xs);
	}

	.comment-meta time {
		color: var(--ink-3);
	}

	.comment-list p {
		margin-top: 6px;
		font-size: var(--fs-sm);
		white-space: pre-wrap;
	}

	.edit-form {
		gap: 14px;
	}

	.form-grid {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 12px;
	}

	.form-actions {
		justify-content: end;
		margin-top: 4px;
	}

	@media (max-width: 520px) {
		.metadata-grid,
		.form-grid {
			grid-template-columns: 1fr;
		}
	}
</style>
