#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// C 수명 비교용 콘솔 예제. 한 단어에서 최대 99바이트를 읽는다.
// scanf와 malloc/free를 쓰므로 MISRA C 전체를 준수하는 예제가 아니다.
enum { CAPACITY = 100 };

static int input_into(char *buffer) {
    return scanf("%99s", buffer) == 1;
}

static char *input_alloc(void) {
    char *buffer = malloc(CAPACITY);
    if (buffer == NULL) {
        return NULL;
    }
    if (!input_into(buffer)) {
        free(buffer);
        return NULL;
    }
    return buffer;
}

int main(int argc, char **argv) {
    if (argc == 1) {
        char word[CAPACITY];
        if (!input_into(word)) {
            return EXIT_FAILURE;
        }
        puts(word);
    } else if (argc == 2 && strcmp(argv[1], "heap") == 0) {
        char *word = input_alloc();
        if (word == NULL) {
            return EXIT_FAILURE;
        }
        puts(word);
        free(word);
    } else {
        fputs("Usage: read_word [heap]\n", stderr);
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}
