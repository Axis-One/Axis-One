<script lang="ts">
	import { apiKeys, modelInventory, otaStatus, performModelAction, performOtaAction, saveApiKeys, setDefaultModel } from '$lib/stores/mockData';
	import type { ModelInfo } from '$lib/types';

	let models: ModelInfo[] = [];
	let busyModel: { id: string | null; action: 'load' | 'unload' | null } = { id: null, action: null };
	let otaBusy = false;
	let dirtyKeys = false;

	let keyDraft = {
		openai: '',
		groq: '',
		axis: ''
	};

	$: models = $modelInventory;
	$: storeKeys = $apiKeys;
	$: if (!dirtyKeys) {
		keyDraft = {
			openai: storeKeys.openai,
			groq: storeKeys.groq,
			axis: storeKeys.axis
		};
	}

	const handleModelAction = async (modelId: string, action: 'load' | 'unload') => {
		busyModel = { id: modelId, action };
		await new Promise((resolve) => setTimeout(resolve, 500));
		performModelAction(modelId, action);
		busyModel = { id: null, action: null };
	};

	const handleDefaultChange = (event: Event) => {
		const target = event.target as HTMLSelectElement;
		setDefaultModel(target.value);
	};

	const handleOta = async (action: 'check' | 'download' | 'apply') => {
		otaBusy = true;
		await performOtaAction(action);
		otaBusy = false;
	};

	const handleKeyInput = (field: keyof typeof keyDraft, value: string) => {
		dirtyKeys = true;
		keyDraft = { ...keyDraft, [field]: value };
	};

	const handleSaveKeys = () => {
		saveApiKeys(keyDraft);
		dirtyKeys = false;
	};

	const updateDraft = (field: keyof typeof keyDraft, event: Event) => {
		const target = event.target as HTMLInputElement;
		handleKeyInput(field, target.value);
	};
</script>

<section class="page-header">
	<div>
		<h1>Models & OTA</h1>
		<p class="context">Manage registry entries, trigger loads and stage over-the-air updates.</p>
	</div>
</section>

<section class="panel">
	<h2>Configured models</h2>
	<div class="panel-body">
		<div class="toolbar" style="margin-bottom: 1rem">
			<label>
				Default runtime
				<select on:change={handleDefaultChange}>
					{#each models as model}
						<option value={model.id} selected={model.isDefault}>{model.id}</option>
					{/each}
				</select>
			</label>
		</div>
		<div class="table-wrapper">
			<table>
				<thead>
					<tr>
						<th>Model</th>
						<th>Path</th>
						<th>Threads</th>
						<th>Tokens</th>
						<th>Status</th>
						<th></th>
					</tr>
				</thead>
				<tbody>
					{#each models as model}
						<tr>
							<td>
								<div style="display: flex; flex-direction: column">
									<strong>{model.id}</strong>
									<small>{model.isDefault ? 'Default' : 'Optional'}</small>
								</div>
							</td>
							<td>{model.path}</td>
							<td>{model.numThreads}</td>
							<td>{model.maxTokens}</td>
							<td>
								<span class={`chip ${model.isLoaded ? 'success' : 'warning'}`}>
									{model.isLoaded ? 'Loaded' : 'Not loaded'}
								</span>
							</td>
							<td>
								<div class="toolbar">
									<button
										class="btn btn-primary"
										on:click={() => handleModelAction(model.id, 'load')}
										disabled={busyModel.id === model.id || model.isLoaded}
									>
										{busyModel.id === model.id && busyModel.action === 'load' ? 'Loading…' : 'Load'}
									</button>
									<button
										class="btn btn-ghost"
										on:click={() => handleModelAction(model.id, 'unload')}
										disabled={busyModel.id === model.id || !model.isLoaded}
									>
										{busyModel.id === model.id && busyModel.action === 'unload' ? 'Unloading…' : 'Unload'}
									</button>
								</div>
							</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
	</div>
</section>

<section class="panel">
	<h2>OTA channel</h2>
	<div class="panel-body">
		<div style="display: flex; flex-direction: column; gap: 0.4rem">
			<div><strong>Current version:</strong> {$otaStatus.currentVersion}</div>
			<div><strong>Available:</strong> {$otaStatus.availableVersion ?? 'Up to date'}</div>
			<div><strong>Status:</strong> {$otaStatus.status}</div>
			{#if $otaStatus.releaseNotes}
				<div><strong>Notes:</strong> {$otaStatus.releaseNotes}</div>
			{/if}
		</div>
		<div class="toolbar" style="margin-top: 1rem">
			<button class="btn btn-secondary" on:click={() => handleOta('check')} disabled={otaBusy}>
				Check for updates
			</button>
			<button class="btn btn-secondary" on:click={() => handleOta('download')} disabled={otaBusy}>
				Download update
			</button>
			<button class="btn btn-primary" on:click={() => handleOta('apply')} disabled={otaBusy || !$otaStatus.downloaded}>
				Apply update
			</button>
		</div>
	</div>
</section>

<section class="panel">
	<h2>API keys</h2>
	<div class="panel-body">
		<div class="form-grid">
			<label>
				OpenAI compatible key
				<input
					type="text"
					value={keyDraft.openai}
					on:input={(event) => updateDraft('openai', event)}
					placeholder="sk-..."
				/>
			</label>
			<label>
				Groq key
				<input
					type="text"
					value={keyDraft.groq}
					on:input={(event) => updateDraft('groq', event)}
					placeholder="gk-..."
				/>
			</label>
			<label>
				Axis service key
				<input
					type="text"
					value={keyDraft.axis}
					on:input={(event) => updateDraft('axis', event)}
					placeholder="axis-..."
				/>
			</label>
		</div>
		<div class="toolbar" style="margin-top: 1rem">
			<button class="btn btn-primary" type="button" on:click={handleSaveKeys}>
				Save keys
			</button>
			{#if $apiKeys.updatedAt}
				<span class="meta">Last saved {$apiKeys.updatedAt}</span>
			{/if}
		</div>
	</div>
</section>

<style>
	select,
	input[type='text'] {
		margin-top: 0.3rem;
		width: 100%;
		padding: 0.55rem 0.75rem;
		border-radius: 0.7rem;
		border: 1px solid var(--border);
		background: rgba(15, 23, 42, 0.6);
		color: var(--text);
	}

	.form-grid {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
		gap: 1rem;
	}

	label {
		font-size: 0.9rem;
		color: var(--text-muted);
		display: flex;
		flex-direction: column;
		gap: 0.25rem;
	}
</style>
