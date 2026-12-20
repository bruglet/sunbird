#include <brotli/decode.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#define CHUNK_SIZE (64 * 1024)

static int write_all(const uint8_t *buf, size_t len) {
    size_t offset = 0;
    while (offset < len) {
        size_t written = fwrite(buf + offset, 1, len - offset, stdout);
        if (written == 0) {
            return -1;
        }
        offset += written;
    }
    return 0;
}

int main(void) {
    BrotliDecoderState *state = BrotliDecoderCreateInstance(NULL, NULL, NULL);
    if (state == NULL) {
        fprintf(stderr, "unbrotli: failed to allocate decoder state\n");
        return 1;
    }

    uint8_t *in_buf = malloc(CHUNK_SIZE);
    uint8_t *out_buf = malloc(CHUNK_SIZE);
    if (in_buf == NULL || out_buf == NULL) {
        fprintf(stderr, "unbrotli: out of memory\n");
        free(in_buf);
        free(out_buf);
        BrotliDecoderDestroyInstance(state);
        return 1;
    }

    size_t available_in = 0;
    const uint8_t *next_in = in_buf;
    BrotliDecoderResult result = BROTLI_DECODER_RESULT_NEEDS_MORE_INPUT;
    int exit_code = 1;

    for (;;) {
        if (result == BROTLI_DECODER_RESULT_NEEDS_MORE_INPUT) {
            if (available_in == 0) {
                if (feof(stdin)) {
                    fprintf(stderr, "unbrotli: unexpected end of input\n");
                    goto cleanup;
                }
                available_in = fread(in_buf, 1, CHUNK_SIZE, stdin);
                if (available_in == 0) {
                    if (ferror(stdin)) {
                        fprintf(stderr, "unbrotli: read error\n");
                    } else {
                        fprintf(stderr, "unbrotli: unexpected end of input\n");
                    }
                    goto cleanup;
                }
                next_in = in_buf;
            }
        }

        size_t available_out = CHUNK_SIZE;
        uint8_t *next_out = out_buf;
        result = BrotliDecoderDecompressStream(
            state, &available_in, &next_in, &available_out, &next_out, NULL);

        size_t produced = CHUNK_SIZE - available_out;
        if (produced > 0 && write_all(out_buf, produced) != 0) {
            fprintf(stderr, "unbrotli: write error\n");
            goto cleanup;
        }

        if (result == BROTLI_DECODER_RESULT_SUCCESS) {
            if (fflush(stdout) != 0) {
                fprintf(stderr, "unbrotli: flush error\n");
                goto cleanup;
            }
            exit_code = 0;
            goto cleanup;
        }
        if (result == BROTLI_DECODER_RESULT_ERROR) {
            fprintf(stderr, "unbrotli: decode error: %s\n",
                    BrotliDecoderErrorString(BrotliDecoderGetErrorCode(state)));
            goto cleanup;
        }
    }

cleanup:
    free(in_buf);
    free(out_buf);
    BrotliDecoderDestroyInstance(state);
    return exit_code;
}
