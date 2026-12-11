/*
 * HcomUart waveform protocol demo.
 *
 * Rolling 8-channel sample:
 *   S,ch0,ch1,ch2,ch3,ch4,ch5,ch6,ch7\n
 *
 * Full-frame waveform refresh:
 *   F,ch,x0,dx,y0,y1,y2,...\n
 *
 * Binary FFT frame supported by the PyQt tool:
 *   128 payload bytes + 0xFF 0xFF frame tail = 130 bytes
 *
 * The protocol is text-based on purpose. It is easy to printf from MCU
 * firmware and cheap for the PC tool to parse line by line.
 */

#include <math.h>
#include <stdint.h>
#include <stdio.h>

static void uart_write_string(const char *s)
{
    /*
     * Replace this with your UART TX function, for example:
     * HAL_UART_Transmit(&huart1, (uint8_t *)s, strlen(s), 100);
     */
    (void)s;
}

void send_rolling_sample_demo(uint32_t tick)
{
    char line[160];
    int values[8];

    for (int ch = 0; ch < 8; ch++) {
        values[ch] = (int)(1000.0f * sinf((tick + ch * 20) * 0.02f));
    }

    snprintf(line, sizeof(line),
             "S,%d,%d,%d,%d,%d,%d,%d,%d\n",
             values[0], values[1], values[2], values[3],
             values[4], values[5], values[6], values[7]);
    uart_write_string(line);
}

void send_full_frame_demo(uint8_t channel)
{
    char line[4096];
    int offset = 0;
    const float x0 = 0.0f;
    const float dx = 0.01f;
    const int count = 256;

    offset += snprintf(line + offset, sizeof(line) - offset,
                       "F,%u,%.3f,%.3f", channel, x0, dx);

    for (int i = 0; i < count && offset < (int)sizeof(line) - 24; i++) {
        int y = (int)(1000.0f * sinf(i * 0.08f));
        offset += snprintf(line + offset, sizeof(line) - offset, ",%d", y);
    }

    snprintf(line + offset, sizeof(line) - offset, "\n");
    uart_write_string(line);
}

void send_fft_binary_frame_demo(const uint8_t *fft_payload_128)
{
    uint8_t frame[130];

    for (int i = 0; i < 128; i++) {
        frame[i] = fft_payload_128[i];
    }
    frame[128] = 0xFF;
    frame[129] = 0xFF;

    /*
     * Send exactly 130 bytes. Do not use strlen here because binary payload
     * can contain 0x00.
     */
    /* UART1_SendString(frame, sizeof(frame)); */
}
