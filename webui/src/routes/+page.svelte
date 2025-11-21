<script lang="ts">
	import ChatComposer from '$lib/components/chat/ChatComposer.svelte';
	import ChatMessage from '$lib/components/chat/ChatMessage.svelte';
	import StatCard from '$lib/components/dashboard/StatCard.svelte';
	import { chatMessages, modelInventory, sendMockMessage } from '$lib/stores/mockData';
	import type { ModelInfo } from '$lib/types';

	let sending = false;
	let models: ModelInfo[] = [];

	$: models = $modelInventory;
	$: defaultModel = models.find((model) => model.isDefault) ?? models[0];
	$: loadedModels = models.filter((model) => model.isLoaded).length;

	const handleSend = async (event: CustomEvent<{ content: string }>) => {
		sending = true;
		await sendMockMessage(event.detail.content);
		sending = false;
	};
</script>

<section class="page-header">
	<div>
		<h1>Chat</h1>
		<p class="context">Stream completions from the active local model.</p>
	</div>
	<div class="toolbar">
		<a class="btn btn-secondary" href="/settings">
			Manage models
		</a>
	</div>
</section>

<div class="cards-grid">
	<StatCard
		label="Active model"
		value={defaultModel ? defaultModel.id : 'Not configured'}
		subtext={defaultModel?.path ?? 'Select a model in Settings'}
	/>
	<StatCard
		label="Context window"
		value={defaultModel ? `${defaultModel.maxTokens} tokens` : '—'}
		subtext={defaultModel ? `${defaultModel.numThreads} threads` : ''}
	/>
	<StatCard
		label="Loaded models"
		value={`${loadedModels} / ${models.length}`}
		subtext="Uses runtime cache"
		accent="success"
	/>
	<StatCard label="Demo mode" value="Streaming mock responses" subtext="Backend wiring pending" accent="warning" />
</div>

<section class="panel">
	<h2>Conversation</h2>
	<div class="panel-body">
		{#if $chatMessages.length === 0}
			<div class="empty-placeholder">
				<p>Ask a question to start a conversation with the appliance.</p>
			</div>
		{:else}
			<div class="chat-thread">
				{#each $chatMessages as message (message.id)}
					<ChatMessage {message} />
				{/each}
			</div>
		{/if}
		<ChatComposer on:send={handleSend} disabled={sending} />
	</div>
</section>
