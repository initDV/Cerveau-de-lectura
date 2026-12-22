package org.lectura.cerveau.core

/**
 * Upstream Sentence-Transformers multilingual MiniLM-L12-v2, official ARM64 ONNX export.
 * Download is explicit and on-demand; inference itself never accesses the network.
 */
object ProcessorMiniLmBundle {
    const val MODEL_ID = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    const val REVISION = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"
    const val LICENSE = "Apache-2.0"
    const val MODEL_SHA256 = "783fea82d71a58179b830a4dbd2d58447e640609e98eedf9ffa12622d375a672"
    const val TOKENIZER_SHA256 = "2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8"
    const val MODEL_BYTES = 118_412_398L
    const val TOKENIZER_BYTES = 9_081_518L
    const val EMBEDDING_DIMENSION = 384
    const val MAX_TOKENS = 256

    fun artifacts(): List<PinnedArtifact> = listOf(
        PinnedArtifact(
            name = "minilm-qint8-arm64.onnx",
            httpsUrl = "https://huggingface.co/$MODEL_ID/resolve/$REVISION/onnx/model_qint8_arm64.onnx",
            sha256 = MODEL_SHA256,
            maxBytes = MODEL_BYTES
        ),
        PinnedArtifact(
            name = "tokenizer.json",
            httpsUrl = "https://huggingface.co/$MODEL_ID/resolve/$REVISION/tokenizer.json",
            sha256 = TOKENIZER_SHA256,
            maxBytes = TOKENIZER_BYTES
        )
    )
}
