package main

import (
	"fmt"
	"log"
	"os"
	"os/exec"
	"strconv"
	"sync"
	"time"
)

func main() {
	n, err := strconv.Atoi(os.Getenv("SLOTS"))
	if os.Getenv("SLOTS") == "" {
		n = 3
	} else if err != nil || n < 1 || n > 32 {
		log.Fatal("SLOTS must be 1..32")
	}
	host, _ := os.Hostname()
	var wg sync.WaitGroup
	for i := 0; i < n; i++ {
		wg.Add(1)
		go func(id string) {
			defer wg.Done()
			for {
				cmd := exec.Command("python", "worker.py", id)
				cmd.Stdout = os.Stdout
				cmd.Stderr = os.Stderr
				err := cmd.Run()
				log.Printf("slot %s exited: %v; restarting", id, err)
				time.Sleep(time.Second)
			}
		}(fmt.Sprintf("%s-%d", host, i))
	}
	wg.Wait()
}
