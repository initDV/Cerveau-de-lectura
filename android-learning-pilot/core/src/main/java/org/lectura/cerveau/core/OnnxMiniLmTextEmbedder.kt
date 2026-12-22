package org.lectura.cerveau.core

import ai.djl.huggingface.tokenizers.HuggingFaceTokenizer
import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import ai.onnxruntime.TensorInfo
import java.io.Closeable
import java.nio.LongBuffer
import java.nio.file.Path
import kotlin.math.sqrt

/** CPU ONNX encoder for the pinned MiniLM qint8 ARM64 graph. All work stays on-device. */
class OnnxMiniLmTextEmbedder private constructor(
    private val tokenizer: HuggingFaceTokenizer,
    private val environment: OrtEnvironment,
    private val session: OrtSession
) : LocalTextEmbedder, Closeable {
    override val modelSha256: String = ProcessorMiniLmBundle.MODEL_SHA256
    override val tokenizerSha256: String = ProcessorMiniLmBundle.TOKENIZER_SHA256
    override val dimension: Int = ProcessorMiniLmBundle.EMBEDDING_DIMENSION

    override fun embed(text: String, role: String): FloatArray {
        require(role == "query" || role == "passage")
        require(text.isNotBlank())
        val encoding = tokenizer.encode(text)
        val ids = encoding.ids.take(ProcessorMiniLmBundle.MAX_TOKENS).toLongArray()
        val mask = encoding.attentionMask.take(ids.size).toLongArray()
        require(ids.isNotEmpty() && ids.size == mask.size)
        val inputs = linkedMapOf<String, OnnxTensor>()
        try {
            inputs["input_ids"] = OnnxTensor.createTensor(
                environment, LongBuffer.wrap(ids), longArrayOf(1, ids.size.toLong())
            )
            inputs["attention_mask"] = OnnxTensor.createTensor(
                environment, LongBuffer.wrap(mask), longArrayOf(1, mask.size.toLong())
            )
            val names = session.inputNames
            if ("token_type_ids" in names) {
                inputs["token_type_ids"] = OnnxTensor.createTensor(
                    environment, LongBuffer.wrap(LongArray(ids.size)), longArrayOf(1, ids.size.toLong())
                )
            }
            session.run(inputs).use { outputs ->
                val tensor = outputs[0].value as? OnnxTensor ?: error("Sortie ONNX non tensor")
                val info = tensor.info as TensorInfo
                val shape = info.shape
                val rawBuffer = tensor.floatBuffer
                val raw = FloatArray(rawBuffer.remaining()).also(rawBuffer::get)
                val vector = when {
                    shape.size == 2 && shape[0] == 1L && shape[1] == dimension.toLong() -> raw
                    shape.size == 3 && shape[0] == 1L && shape[2] == dimension.toLong() -> {
                        val tokens = minOf(shape[1].toInt(), ids.size)
                        require(tokens > 0 && raw.size >= tokens * dimension)
                        val pooled = FloatArray(dimension)
                        var count = 0f
                        for (token in 0 until tokens) {
                            if (mask[token] == 0L) continue
                            val offset = token * dimension
                            for (i in 0 until dimension) pooled[i] += raw[offset + i]
                            count += 1f
                        }
                        require(count > 0f)
                        for (i in pooled.indices) pooled[i] /= count
                        pooled
                    }
                    else -> error("Sortie MiniLM ONNX inattendue: ${shape.contentToString()}")
                }
                val norm = sqrt(vector.sumOf { it.toDouble() * it.toDouble() }).toFloat()
                require(norm.isFinite() && norm > 1e-12f && vector.all(Float::isFinite))
                return FloatArray(dimension) { vector[it] / norm }
            }
        } finally {
            inputs.values.forEach { runCatching { it.close() } }
        }
    }

    override fun close() {
        runCatching { session.close() }
        runCatching { tokenizer.close() }
        runCatching { environment.close() }
    }

    companion object {
        fun load(modelPath: Path, tokenizerPath: Path, threads: Int = 2): OnnxMiniLmTextEmbedder {
            require(threads in 1..8)
            val tokenizer = HuggingFaceTokenizer.newInstance(tokenizerPath)
            val environment = OrtEnvironment.getEnvironment()
            val options = OrtSession.SessionOptions().apply { setIntraOpNumThreads(threads) }
            return try {
                val session = environment.createSession(modelPath.toString(), options)
                require(session.inputNames.containsAll(setOf("input_ids", "attention_mask"))) {
                    "Entrées du modèle MiniLM inconnues"
                }
                OnnxMiniLmTextEmbedder(tokenizer, environment, session)
            } catch (error: Throwable) {
                runCatching { tokenizer.close() }
                runCatching { environment.close() }
                throw error
            } finally {
                options.close()
            }
        }
    }
}
